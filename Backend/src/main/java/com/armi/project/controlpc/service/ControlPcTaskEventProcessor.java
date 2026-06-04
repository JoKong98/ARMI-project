package com.armi.project.controlpc.service;

import java.time.OffsetDateTime;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.util.StringUtils;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.monitoring.ControlPcMetricsRecorder;
import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCompletedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionFailedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionProgressEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.common.websocket.dto.payload.StaffRobotStatusEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
import com.armi.project.common.websocket.publisher.StaffRobotWebSocketPublisher;
import com.armi.project.common.websocket.publisher.TabletWebSocketPublisher;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.controlpc.dto.ControlRequestMapEntry;
import com.armi.project.controlpc.mapper.ControlPcMissionWebSocketMapper;
import com.armi.project.controlpc.mapper.MappedMissionWebSocketEvent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.robotactionlog.entity.RobotActionResult;
import com.armi.project.domain.robotactionlog.entity.RobotActionLog;
import com.armi.project.domain.robotactionlog.entity.RobotErrorCode;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;
import com.armi.project.domain.robotactionlog.repository.RobotActionLogRepository;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Service
@RequiredArgsConstructor
@Slf4j
public class ControlPcTaskEventProcessor {

	private static final Set<String> COMPLETED_STATUSES = Set.of("COMPLETED");
	private static final Set<String> FAILED_STATUSES = Set.of("FAILED", "HW_ERROR");
	private static final Set<String> CANCELED_STATUSES = Set.of("CANCELED");
	private static final Set<String> SAFETY_STOP_STATUSES = Set.of("SAFETY_STOP");
	private static final long ROBOT_RUNTIME_REFRESH_INTERVAL_SECONDS = 30L;
	private static final int TERMINAL_REDIS_FINAL_UPDATE_MAX_ATTEMPTS = 3;
	public static final String ROBOT_DISCONNECTED_ERROR_CODE = "ROBOT_DISCONNECTED";
	private static final String ROBOT_DISCONNECTED_STEP = "grpc_disconnected";
	private static final String ROBOT_DISCONNECTED_MESSAGE = "로봇 제어 PC 연결이 끊겼습니다.";

	private final ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;
	private final ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;
	private final ObjectProvider<RobotActionLogRepository> robotActionLogRepositoryProvider;
	private final ControlPcMissionWebSocketMapper webSocketMapper;
	private final MissionWebSocketPublisher missionWebSocketPublisher;
	private final TabletWebSocketPublisher tabletWebSocketPublisher;
	private final StaffRobotWebSocketPublisher staffRobotWebSocketPublisher;
	private final MissionService missionService;
	private final ControlPcMetricsRecorder metricsRecorder;
	private final ControlPcEventLogGate eventLogGate;
	private final MissionWebSocketPublishGate missionWebSocketPublishGate;
	private final ControlPcMissionContextResolver contextResolver;
	private final ControlPcRuntimeUpdater runtimeUpdater;
	private final RobotMissionFailureCoordinator robotMissionFailureCoordinator;
	private final RobotMissionFailureLogGate robotMissionFailureLogGate;
	private final ConcurrentMap<String, GlobalRobotStatusPublishSnapshot> lastGlobalRobotStatusPublishedSnapshotByRobotId =
		new ConcurrentHashMap<>();

	@Transactional
	public void process(ControlPcTaskEvent event) {
		OffsetDateTime now = OffsetDateTime.now();
		metricsRecorder.recordTaskEvent(event);
		ControlPcMissionResolutionResult context = contextResolver.resolve(event);
		ControlPcLogDecision resolutionLogDecision = isMissionlessHwError(event)
			? ControlPcLogDecision.suppressed(
				LogScope.MISSION_RESOLUTION_FAILED,
				new ControlPcLogThrottleKey(
					LogScope.MISSION_RESOLUTION_FAILED,
					event.robotId(),
					event.controlRequestId(),
					event.missionId(),
					normalizeTaskStatus(event)
				)
			)
			: eventLogGate.logMissionResolution(event, context.sourceLogValue(), context.missionId());
		if (!context.missionResolved()) {
			handleNoMissionEvent(event, resolutionLogDecision, now);
			return;
		}
		if (isFinalEvent(event)) {
			handleTerminalEvent(event, context, now);
			return;
		}
		handleNormalEvent(event, context, now);
	}

	private void handleNoMissionEvent(
		ControlPcTaskEvent event,
		ControlPcLogDecision resolutionLogDecision,
		OffsetDateTime now
	) {
		if (isMissionlessHwError(event)) {
			long nowMs = System.currentTimeMillis();
			if (robotMissionFailureLogGate.shouldLogMissionlessHwError(event.robotId(), event.errorCode(), nowMs)) {
				log.warn(
					"MISSIONLESS_HW_ERROR_DETECTED. robotId={}, errorCode={}, currentStep={}, timestampUnixMs={}",
					event.robotId(),
					event.errorCode(),
					event.currentStep(),
					event.timestampUnixMs()
				);
			}
			robotMissionFailureCoordinator.failActiveRobotMissionByHwError(event.robotId(), event);
			eventLogGate.logMissingMissionContext(event, resolutionLogDecision.warningHandled());
			return;
		}
		updateRobotRuntimeState(event, null, null, now);
		publishGlobalRobotStatusIfNeeded(event, now);
		log.debug(
			"미션 WebSocket 발행 생략. reason=no_mission_id, controlRequestId={}, robotId={}, taskStatus={}",
			event.controlRequestId(),
			event.robotId(),
			event.taskStatus()
		);
		eventLogGate.logMissingMissionContext(event, resolutionLogDecision.warningHandled());
	}

	private void handleTerminalEvent(
		ControlPcTaskEvent event,
		ControlPcMissionResolutionResult context,
		OffsetDateTime now
	) {
		Long missionId = context.missionId();
		Optional<Mission> missionOptional = findMissionForTerminalEvent(missionId);
		if (missionOptional.isEmpty()) {
			log.warn(
				"TERMINAL_FINALIZATION_FAILED. missionId={}, controlRequestId={}, taskStatus={}",
				missionId,
				event.controlRequestId(),
				event.taskStatus()
			);
			return;
		}
		Mission mission = missionOptional.get();
		if (mission.getMissionStatus().isTerminal()) {
			supplementFinalActionLogIfNeeded(event);
			if (!missionWebSocketPublishGate.hasTerminalPublished(missionId)) {
				log.info(
					"TERMINAL_DUPLICATE_RETRY_REGISTERED. reason=terminal_marker_missing, missionId={}, current={}, controlRequestId={}, taskStatus={}",
					missionId,
					mission.getMissionStatus(),
					event.controlRequestId(),
					event.taskStatus()
				);
				registerTerminalAfterCommitPublish(
					event,
					context,
					null,
					now,
					false
				);
				return;
			}
			missionWebSocketPublishGate.decide(event, missionId, now);
			return;
		}
		if (!finalizeTerminalDbState(event, mission)) {
			log.warn(
				"TERMINAL_FINALIZATION_FAILED. missionId={}, controlRequestId={}, taskStatus={}",
				missionId,
				event.controlRequestId(),
				event.taskStatus()
			);
			return;
		}
		if ("RETURN_HOME".equalsIgnoreCase(event.taskType())) {
			log.info(
				"RETURN_HOME_TERMINAL_PROCESSED. missionId={}, controlRequestId={}, robotId={}, taskStatus={}, result={}, errorCode={}, retryCount={}, executionTimeMs={}",
				missionId,
				event.controlRequestId(),
				context.robotId(),
				event.taskStatus(),
				event.result(),
				event.errorCode(),
				event.retryCount(),
				event.executionTimeMs()
			);
		}
		TerminalRuntimeUpdatePlan terminalPlan = runtimeUpdater.planTerminal(event, context, now);
		registerTerminalAfterCommitPublish(event, context, terminalPlan, now);
	}

	private void handleNormalEvent(
		ControlPcTaskEvent event,
		ControlPcMissionResolutionResult context,
		OffsetDateTime now
	) {
		Long missionId = context.missionId();
		NormalRuntimeUpdatePlan runtimePlan = runtimeUpdater.planNormal(event, context, now);
		applyNormalRuntimePlan(runtimePlan, event, missionId);
		MissionPublishDecision webSocketDecision = missionWebSocketPublishGate.decide(event, missionId, now);
		if (webSocketDecision.publish()) {
			MissionPublishResult publishResult = publishMissionWebSocketEvent(event, context, now, webSocketDecision);
			if (publishResult.success()) {
				missionWebSocketPublishGate.markPublished(missionId, event, now);
			}
			return;
		}
		log.debug(
			"미션 WebSocket 발행 생략. reason={}, missionId={}, taskStatus={}, progressPercent={}",
			webSocketDecision.reason(),
			missionId,
			event.taskStatus(),
			event.progressPercent()
		);
	}

	@Transactional
	public void handleRobotDisconnected(String robotId) {
		if (!StringUtils.hasText(robotId)) {
			return;
		}
		RobotRuntimeState current = findRobotRuntime(robotId);
		Long missionId = current != null ? current.currentMissionId() : null;
		if (missionId != null) {
			process(disconnectedEvent(robotId, missionId));
		}
		updateRobotRuntimeOffline(robotId, missionId);
	}

	private Optional<Mission> findMissionForTerminalEvent(Long missionId) {
		try {
			return Optional.of(missionService.getMission(missionId));
		} catch (RuntimeException e) {
			log.warn("Mission DB 상태 조회 실패: missionId={}", missionId, e);
			return Optional.empty();
		}
	}

	private boolean finalizeTerminalDbState(ControlPcTaskEvent event, Mission mission) {
		return updateFinalActionLog(event) && updateMissionStatusInDb(event, mission);
	}

	private void registerTerminalAfterCommitPublish(
		ControlPcTaskEvent event,
		ControlPcMissionResolutionResult context,
		TerminalRuntimeUpdatePlan terminalPlan,
		OffsetDateTime now
	) {
		registerTerminalAfterCommitPublish(event, context, terminalPlan, now, true);
	}

	private void registerTerminalAfterCommitPublish(
		ControlPcTaskEvent event,
		ControlPcMissionResolutionResult context,
		TerminalRuntimeUpdatePlan terminalPlan,
		OffsetDateTime now,
		boolean updateRedis
	) {
		Long missionId = context.missionId();
		MissionPublishDecision decision = missionWebSocketPublishGate.decide(event, missionId, now);
		if (!decision.publish()) {
			log.warn(
				"TERMINAL_WEBSOCKET_PUBLISH_FAILED. reason=publish_gate_skip, gateReason={}, missionId={}, taskStatus={}",
				decision.reason(),
				missionId,
				event.taskStatus()
			);
			return;
		}
		if (!TransactionSynchronizationManager.isSynchronizationActive()) {
			log.warn(
				"TERMINAL_AFTER_COMMIT_UNAVAILABLE. missionId={}, controlRequestId={}, taskStatus={}",
				missionId,
				event.controlRequestId(),
				event.taskStatus()
			);
			return;
		}
		log.info(
			"{}. missionId={}, controlRequestId={}, taskStatus={}",
			isSafetyStopEvent(event)
				? "SAFETY_STOP_AFTER_COMMIT_PUBLISH_REGISTERED"
				: "TERMINAL_AFTER_COMMIT_PUBLISH_REGISTERED",
			missionId,
			event.controlRequestId(),
			event.taskStatus()
		);
		TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
			@Override
			public void afterCommit() {
				runTerminalAfterCommitPublish(event, context, terminalPlan, now, decision, updateRedis);
			}
		});
	}

	private void runTerminalAfterCommitPublish(
		ControlPcTaskEvent event,
		ControlPcMissionResolutionResult context,
		TerminalRuntimeUpdatePlan terminalPlan,
		OffsetDateTime now,
		MissionPublishDecision decision,
		boolean updateRedis
	) {
		Long missionId = context.missionId();
		try {
			if (updateRedis && !updateTerminalRedisStateWithRetry(event, terminalPlan)) {
				log.error(
					"TERMINAL_REDIS_FINAL_UPDATE_FAILED. missionId={}, controlRequestId={}, taskStatus={}",
					missionId,
					event.controlRequestId(),
					event.taskStatus()
				);
			}
			MissionPublishResult publishResult =
				publishMissionWebSocketEvent(event, context, now, decision);
			if (!publishResult.success()) {
				log.error(
					"TERMINAL_WEBSOCKET_PUBLISH_FAILED. missionId={}, controlRequestId={}, taskStatus={}, reason={}",
					missionId,
					event.controlRequestId(),
					event.taskStatus(),
					publishResult.reason()
				);
				return;
			}
			missionWebSocketPublishGate.markPublished(missionId, event, now);
			cleanupTerminalPublishGate(missionId, event);
			log.info(
				"TERMINAL_PUBLISH_SUCCEEDED. missionId={}, controlRequestId={}, taskStatus={}",
				missionId,
				event.controlRequestId(),
				event.taskStatus()
			);
		} catch (RuntimeException e) {
			log.error(
				"TERMINAL_WEBSOCKET_PUBLISH_FAILED. missionId={}, controlRequestId={}, taskStatus={}",
				missionId,
				event.controlRequestId(),
				event.taskStatus(),
				e
			);
		}
	}

	private boolean updateTerminalRedisStateWithRetry(ControlPcTaskEvent event, TerminalRuntimeUpdatePlan terminalPlan) {
		for (int attempt = 1; attempt <= TERMINAL_REDIS_FINAL_UPDATE_MAX_ATTEMPTS; attempt++) {
			if (updateTerminalRedisState(event, terminalPlan)) {
				if (attempt > 1) {
					log.info(
						"TERMINAL_REDIS_FINAL_UPDATE_RETRY_SUCCEEDED. controlRequestId={}, taskStatus={}, attempt={}",
						event.controlRequestId(),
						event.taskStatus(),
						attempt
					);
				}
				return true;
			}
			if (attempt < TERMINAL_REDIS_FINAL_UPDATE_MAX_ATTEMPTS) {
				log.warn(
					"TERMINAL_REDIS_FINAL_UPDATE_RETRY_SCHEDULED. controlRequestId={}, taskStatus={}, nextAttempt={}",
					event.controlRequestId(),
					event.taskStatus(),
					attempt + 1
				);
			}
		}
		return false;
	}

	private boolean updateTerminalRedisState(ControlPcTaskEvent event, TerminalRuntimeUpdatePlan terminalPlan) {
		try {
			return applyRequiredRuntimeWrite(event, terminalPlan.mission())
				&& applyRequiredRuntimeWrite(event, terminalPlan.robot())
				&& applyRequiredRuntimeWrite(event, terminalPlan.tablet());
		} catch (RuntimeException e) {
			log.error(
				"TERMINAL_REDIS_FINAL_UPDATE_FAILED. controlRequestId={}, taskStatus={}",
				event.controlRequestId(),
				event.taskStatus(),
				e
			);
			return false;
		}
	}

	private void applyNormalRuntimePlan(
		NormalRuntimeUpdatePlan runtimePlan,
		ControlPcTaskEvent event,
		Long missionId
	) {
		applyOptionalRuntimeWrite(runtimePlan.mission(), event, missionId);
		applyOptionalRuntimeWrite(runtimePlan.robot(), event, missionId);
	}

	private void applyOptionalRuntimeWrite(RuntimeWriteDecision decision, ControlPcTaskEvent event, Long missionId) {
		if (decision.write()) {
			applyRuntimeWrite(decision);
			return;
		}
		if (decision.target() == RuntimeWriteTarget.MISSION) {
			log.debug(
				"미션 runtime 갱신 생략. reason={}, missionId={}, taskStatus={}, progressPercent={}",
				decision.reason(),
				missionId,
				event.taskStatus(),
				event.progressPercent()
			);
			return;
		}
		log.debug(
			"로봇 runtime 갱신 생략. reason={}, missionId={}, robotId={}, taskStatus={}",
			decision.reason(),
			missionId,
			event.robotId(),
			event.taskStatus()
		);
	}

	private boolean applyRequiredRuntimeWrite(ControlPcTaskEvent event, RuntimeWriteDecision decision) {
		if (!decision.write()) {
			log.error(
				"TERMINAL_REDIS_FINAL_UPDATE_FAILED. target={}, reason={}, controlRequestId={}, taskStatus={}",
				decision.target(),
				decision.reason(),
				event.controlRequestId(),
				event.taskStatus()
			);
			return false;
		}
		return applyRuntimeWrite(decision);
	}

	private boolean applyRuntimeWrite(RuntimeWriteDecision decision) {
		return switch (decision.target()) {
			case MISSION -> updateMissionRuntimeState((UpdateMissionRuntimeStateCommand)decision.command());
			case ROBOT -> writeRobotRuntimeState((UpdateRobotRuntimeStateCommand)decision.command());
			case TABLET -> writeTabletRuntimeState((UpdateTabletRuntimeStateCommand)decision.command());
		};
	}

	private void cleanupTerminalPublishGate(Long missionId, ControlPcTaskEvent event) {
		try {
			missionWebSocketPublishGate.clear(missionId);
		} catch (RuntimeException e) {
			log.warn(
				"TERMINAL_CLEANUP_FAILED. missionId={}, controlRequestId={}, taskStatus={}",
				missionId,
				event.controlRequestId(),
				event.taskStatus(),
				e
			);
		}
	}

	private boolean updateMissionRuntimeState(UpdateMissionRuntimeStateCommand command) {
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			log.debug(
				"미션 runtime 갱신 생략. reason=store_unavailable, missionId={}, taskStatus={}",
				command.missionId(),
				command.taskStatus()
			);
			return false;
		}
		store.update(command);
		log.debug(
			"미션 runtime 갱신 완료. missionId={}, missionStatus={}, taskStatus={}, currentStep={}, progressPercent={}",
			command.missionId(),
			command.missionStatus(),
			command.taskStatus(),
			command.currentStep(),
			command.progressPercent()
		);
		return true;
	}

	private boolean writeRobotRuntimeState(UpdateRobotRuntimeStateCommand command) {
		RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			log.debug(
				"로봇 runtime 갱신 생략. reason=store_unavailable, robotId={}, missionId={}",
				command.robotId(),
				command.currentMissionId()
			);
			return false;
		}
		store.update(command);
		log.debug(
			"로봇 runtime 갱신 완료. missionId={}, robotId={}, robotStatus={}, taskStatus={}, errorCode={}",
			command.currentMissionId(),
			command.robotId(),
			command.robotStatus(),
			command.lastTaskStatus(),
			command.lastErrorCode()
		);
		return true;
	}

	private boolean writeTabletRuntimeState(UpdateTabletRuntimeStateCommand command) {
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			log.debug(
				"태블릿 runtime 최종 갱신 생략. reason=store_unavailable, tabletId={}, missionId={}",
				command.tabletId(),
				command.missionId()
			);
			return false;
		}
		store.update(command);
		log.debug(
			"태블릿 runtime 최종 갱신 완료. missionId={}, tabletId={}",
			command.missionId(),
			command.tabletId()
		);
		return true;
	}

	private MissionPublishResult publishMissionWebSocketEvent(
		ControlPcTaskEvent event,
		ControlPcMissionResolutionResult context,
		OffsetDateTime now,
		MissionPublishDecision decision
	) {
		Long missionId = context.missionId();
		try {
			String normalizedStatus = StringUtils.hasText(event.taskStatus()) ? event.taskStatus().toUpperCase() : "";
			String tabletId = context.tabletId();
			if (CANCELED_STATUSES.contains(normalizedStatus)) {
				MissionCanceledEventPayload payload = new MissionCanceledEventPayload(
					"MISSION_CANCELED",
					timestampUnixMs(event),
					event.controlRequestId(),
					missionId,
					context.requestId(),
					context.sessionId(),
					tabletId,
					context.robotId(),
					MissionStatus.CANCELED,
					event.taskType(),
					failureReason(event),
					event.message(),
					now,
					event.taskStatus(),
					event.currentStep(),
					event.progressPercent(),
					event.errorCode(),
					event.result(),
					event.selectedLabel(),
					event.selectedScore(),
					event.selectedPosition(),
					event.selectedGraspType(),
					event.selectedGraspQuality(),
					event.selectedGraspSource(),
					event.planMode(),
					event.snapshotPath(),
					event.retryCount(),
					event.executionTimeMs()
				);
				boolean missionPublished = missionWebSocketPublisher.publishCanceled(missionId, payload);
				boolean tabletPublished = publishTabletWebSocketEvent(tabletId, WebSocketEventType.MISSION_CANCELED, payload);
				logMissionWebSocketPublishResult(missionId, tabletId, WebSocketEventType.MISSION_CANCELED,
					missionPublished, tabletPublished);
				return MissionPublishResult.of(
					missionPublished,
					tabletPublished,
					decision.terminal(),
					decision.reason().name()
				);
			}
			MappedMissionWebSocketEvent mapped = webSocketMapper.toMissionWebSocketEvent(
				withResolvedEventContext(event, context)
			);
			boolean missionPublished = switch (mapped.eventType()) {
				case MISSION_PROGRESS -> missionWebSocketPublisher.publishMissionProgress(
					missionId, (MissionProgressEventPayload)mapped.payload());
				case MISSION_COMPLETED -> missionWebSocketPublisher.publishMissionCompleted(
					missionId, (MissionCompletedEventPayload)mapped.payload());
				case MISSION_FAILED -> missionWebSocketPublisher.publishMissionFailed(
					missionId, (MissionFailedEventPayload)mapped.payload());
				case SAFETY_STOP -> missionWebSocketPublisher.publishSafetyStop(
					missionId, (SafetyStopEventPayload)mapped.payload());
				default -> {
					log.warn("처리되지 않은 WebSocket 이벤트 타입: {}", mapped.eventType());
					yield false;
				}
			};
			boolean tabletPublished = publishTabletWebSocketEvent(tabletId, mapped.eventType(), mapped.payload());
			logMissionWebSocketPublishResult(missionId, tabletId, mapped.eventType(), missionPublished, tabletPublished);
			return MissionPublishResult.of(
				missionPublished,
				tabletPublished,
				decision.terminal(),
				decision.reason().name()
			);
		} catch (RuntimeException e) {
			log.warn("WebSocket 이벤트 발행 실패: missionId={}", missionId, e);
			return MissionPublishResult.of(false, false, false, decision.reason().name());
		}
	}

	private boolean publishTabletWebSocketEvent(String tabletId, WebSocketEventType eventType, Object payload) {
		if (!StringUtils.hasText(tabletId)) {
			log.debug("tablet WebSocket publish skipped. reason=blank_tablet_id, eventType={}", eventType);
			return true;
		}
		return switch (eventType) {
			case MISSION_PROGRESS -> tabletWebSocketPublisher.missionProgress(
				tabletId, (MissionProgressEventPayload)payload);
			case MISSION_COMPLETED -> tabletWebSocketPublisher.missionCompleted(
				tabletId, (MissionCompletedEventPayload)payload);
			case MISSION_FAILED -> tabletWebSocketPublisher.missionFailed(
				tabletId, (MissionFailedEventPayload)payload);
			case MISSION_CANCELED -> tabletWebSocketPublisher.missionCanceled(
				tabletId, (MissionCanceledEventPayload)payload);
			case SAFETY_STOP -> tabletWebSocketPublisher.safetyStop(tabletId, (SafetyStopEventPayload)payload);
			default -> true;
		};
	}

	private void logMissionWebSocketPublishResult(
		Long missionId,
		String tabletId,
		WebSocketEventType eventType,
		boolean missionPublished,
		boolean tabletPublished
	) {
		if (eventType == WebSocketEventType.MISSION_PROGRESS && missionPublished && tabletPublished) {
			log.debug(
				"Control PC WebSocket publish completed. missionId={}, tabletId={}, eventType={}, missionPublished={}, tabletPublished={}",
				missionId,
				tabletId,
				eventType,
				missionPublished,
				tabletPublished
			);
			return;
		}
		log.info(
			"Control PC WebSocket publish result. missionId={}, tabletId={}, eventType={}, missionPublished={}, tabletPublished={}",
			missionId,
			tabletId,
			eventType,
			missionPublished,
			tabletPublished
		);
	}

	private ControlPcTaskEvent withResolvedEventContext(ControlPcTaskEvent event, ControlPcMissionResolutionResult context) {
		Long resolvedMissionId = event.missionId() != null && event.missionId() != 0L ? event.missionId() : context.missionId();
		String resolvedRobotId = StringUtils.hasText(event.robotId()) ? event.robotId() : context.robotId();
		String resolvedFailReason = failureReason(event);

		if (event.missionId() != null && event.missionId() != 0L
			&& StringUtils.hasText(event.robotId())
			&& sameValue(event.failReason(), resolvedFailReason)) {
			return event;
		}
		return new ControlPcTaskEvent(
			resolvedMissionId,
			resolvedRobotId,
			event.taskType(),
			event.taskStatus(),
			event.currentStep(),
			event.progressPercent(),
			event.message(),
			event.errorCode(),
			resolvedFailReason,
			event.result(),
			event.retryCount(),
			event.timestampUnixMs(),
			event.selectedLabel(),
			event.selectedScore(),
			event.selectedPosition(),
			event.snapshotPath(),
			event.controlRequestId(),
			event.selectedGraspType(),
			event.selectedGraspQuality(),
			event.selectedGraspSource(),
			event.planMode(),
			event.executionTimeMs()
		);
	}

	private boolean updateFinalActionLog(ControlPcTaskEvent event) {
		if (!StringUtils.hasText(event.controlRequestId())) {
			log.debug(
				"로봇 액션 로그 최종 갱신 생략. reason=blank_control_request_id, taskStatus={}",
				event.taskStatus()
			);
			return true;
		}
		RobotActionLogRepository repository = robotActionLogRepositoryProvider.getIfAvailable();
		if (repository == null) {
			log.debug(
				"로봇 액션 로그 최종 갱신 생략. reason=repository_unavailable, controlRequestId={}",
				event.controlRequestId()
			);
			return true;
		}
		try {
			Optional<RobotActionLog> actionLogOptional =
				repository.findByControlRequestId(event.controlRequestId());
			if (actionLogOptional.isEmpty()) {
				log.warn(
					"로봇 액션 로그 최종 갱신 생략. reason=action_log_not_found, controlRequestId={}, taskStatus={}",
					event.controlRequestId(),
					event.taskStatus()
				);
				return true;
			}
			actionLogOptional.ifPresent(actionLog -> {
				actionLog.recordResult(
					toActionResult(event.taskStatus()),
					toTaskStatus(event.taskStatus()),
					failureReason(event),
					event.executionTimeMs(),
					event.retryCount()
				);
				RobotErrorCode errorCode = toErrorCode(event.errorCode());
				if (errorCode != null) {
					actionLog.recordError(errorCode, failureReason(event));
				}
				repository.save(actionLog);
				log.info(
					"로봇 액션 로그 최종 갱신 완료. controlRequestId={}, taskStatus={}, result={}, errorCode={}",
					event.controlRequestId(),
					event.taskStatus(),
					toActionResult(event.taskStatus()),
					event.errorCode()
				);
			});
			return true;
		} catch (RuntimeException e) {
			log.warn(
				"TERMINAL_FINALIZATION_FAILED. reason=action_log_update_failed, controlRequestId={}, taskStatus={}",
				event.controlRequestId(),
				event.taskStatus(),
				e
			);
			return false;
		}
	}

	private void supplementFinalActionLogIfNeeded(ControlPcTaskEvent event) {
		if (!StringUtils.hasText(event.controlRequestId())) {
			return;
		}
		RobotActionLogRepository repository = robotActionLogRepositoryProvider.getIfAvailable();
		if (repository == null) {
			log.debug(
				"로봇 액션 로그 최종 보완 생략. reason=repository_unavailable, controlRequestId={}",
				event.controlRequestId()
			);
			return;
		}
		try {
			Optional<RobotActionLog> actionLogOptional = repository.findByControlRequestId(event.controlRequestId());
			if (actionLogOptional.isEmpty()) {
				log.warn(
					"로봇 액션 로그 최종 보완 생략. reason=action_log_not_found, controlRequestId={}, taskStatus={}",
					event.controlRequestId(),
					event.taskStatus()
				);
				return;
			}
			RobotActionLog actionLog = actionLogOptional.get();
			if (!shouldSupplementFinalActionLog(actionLog, event)) {
				log.debug(
					"로봇 액션 로그 최종 보완 생략. reason=no_more_specific_final_info, controlRequestId={}, taskStatus={}",
					event.controlRequestId(),
					event.taskStatus()
				);
				return;
			}
			String incomingMessage = failureReason(event);
			String message = moreSpecificText(actionLog.getMessage(), incomingMessage)
				? incomingMessage
				: actionLog.getMessage();
			RobotErrorCode incomingErrorCode = toErrorCode(event.errorCode());
			RobotErrorCode errorCode = incomingErrorCode != null ? incomingErrorCode : actionLog.getErrorCode();
			String errorDetails = errorCode != null && moreSpecificText(actionLog.getErrorDetails(), incomingMessage)
				? incomingMessage
				: actionLog.getErrorDetails();
			actionLog.recordResult(
				actionLog.getResult() != null ? actionLog.getResult() : toActionResult(event.taskStatus()),
				actionLog.getTaskStatus() != null ? actionLog.getTaskStatus() : toTaskStatus(event.taskStatus()),
				message,
				actionLog.getExecutionTimeMs() != null ? actionLog.getExecutionTimeMs() : event.executionTimeMs(),
				actionLog.getRetryCount() != null ? actionLog.getRetryCount() : event.retryCount()
			);
			if (errorCode != null) {
				actionLog.recordError(errorCode, errorDetails);
			}
			repository.save(actionLog);
			log.info(
				"로봇 액션 로그 최종 보완 완료. controlRequestId={}, taskStatus={}, errorCode={}",
				event.controlRequestId(),
				event.taskStatus(),
				event.errorCode()
			);
		} catch (RuntimeException e) {
			log.warn(
				"로봇 액션 로그 최종 보완 실패. controlRequestId={}, taskStatus={}",
				event.controlRequestId(),
				event.taskStatus(),
				e
			);
		}
	}

	private boolean shouldSupplementFinalActionLog(RobotActionLog actionLog, ControlPcTaskEvent event) {
		return actionLog.getResult() == null
			|| actionLog.getTaskStatus() == null
			|| moreSpecificText(actionLog.getMessage(), failureReason(event))
			|| toErrorCode(event.errorCode()) != null && actionLog.getErrorCode() == null
			|| (toErrorCode(event.errorCode()) != null || actionLog.getErrorCode() != null)
				&& moreSpecificText(actionLog.getErrorDetails(), failureReason(event));
	}

	private boolean moreSpecificText(String current, String incoming) {
		if (!StringUtils.hasText(incoming)) {
			return false;
		}
		if (!StringUtils.hasText(current)) {
			return true;
		}
		return !sameValue(current, incoming) && incoming.length() > current.length();
	}

	private boolean updateMissionStatusInDb(ControlPcTaskEvent event, Mission mission) {
		Long missionId = mission.getMissionId();
		try {
			if (mission.getMissionStatus().isTerminal()) {
				log.debug(
					"미션 DB 최종 상태 반영 생략. reason=already_terminal, missionId={}, current={}, taskStatus={}",
					missionId,
					mission.getMissionStatus(),
					event.taskStatus()
				);
				return true;
			}
			MissionStatus before = mission.getMissionStatus();
			String status = event.taskStatus() != null ? event.taskStatus().toUpperCase() : "";
			if (COMPLETED_STATUSES.contains(status)) {
				missionService.changeStatus(mission, MissionStatus.COMPLETED);
			} else if (FAILED_STATUSES.contains(status)) {
				missionService.failMission(mission, failureReason(event));
			} else if (CANCELED_STATUSES.contains(status) || SAFETY_STOP_STATUSES.contains(status)) {
				missionService.cancelMission(mission, failureReason(event));
			}
			log.info(
				"Control PC 이벤트로 미션 최종 상태 반영. missionId={}, before={}, after={}, taskStatus={}, failReason={}",
				missionId,
				before,
				mission.getMissionStatus(),
				event.taskStatus(),
				failureReason(event)
			);
			return true;
		} catch (RuntimeException e) {
			log.warn("Mission DB 상태 갱신 실패: missionId={}", missionId, e);
			return false;
		}
	}

			private boolean updateRobotRuntimeState(
		ControlPcTaskEvent event,
		Long missionId,
		ControlRequestMapEntry mapEntry,
		OffsetDateTime now
	) {
		try {
			RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
			if (store == null) {
				log.debug(
					"로봇 runtime 갱신 생략. reason=store_unavailable, missionId={}, controlRequestId={}",
					missionId,
					event.controlRequestId()
				);
				return false;
			}
			String robotId = valueFrom(event.robotId(), mapEntry != null ? mapEntry.robotId() : null);
			if (!StringUtils.hasText(robotId)) {
				log.debug(
					"로봇 runtime 갱신 생략. reason=blank_robot_id, missionId={}, controlRequestId={}",
					missionId,
					event.controlRequestId()
				);
				return false;
			}
			Optional<RobotRuntimeState> currentState = store.findByRobotId(robotId);
			RobotRuntimeState current = currentState != null ? currentState.orElse(null) : null;
			UpdateRobotRuntimeStateCommand command = buildRobotRuntimeCommand(event, robotId, missionId, now);
			if (!shouldUpdateRobotRuntime(current, command, event, now)) {
				log.debug(
					"로봇 runtime 갱신 생략. reason=throttle_or_duplicate, missionId={}, robotId={}, taskStatus={}",
					missionId,
					robotId,
					event.taskStatus()
				);
				return false;
			}
			store.update(command);
			log.debug(
				"로봇 runtime 갱신 완료. missionId={}, robotId={}, robotStatus={}, taskStatus={}, errorCode={}",
				missionId,
				robotId,
				command.robotStatus(),
				command.lastTaskStatus(),
				command.lastErrorCode()
			);
			return true;
		} catch (RuntimeException e) {
			log.warn("Robot runtime 상태 갱신 실패: missionId={}, controlRequestId={}",
				missionId,
				event.controlRequestId(),
				e
			);
			return false;
		}
	}

	private UpdateRobotRuntimeStateCommand buildRobotRuntimeCommand(
		ControlPcTaskEvent event,
		String robotId,
		Long missionId,
		OffsetDateTime now
	) {
		return new UpdateRobotRuntimeStateCommand(
			robotId,
			toRobotRuntimeStatus(event.taskStatus()),
			toCurrentMissionId(event.taskStatus(), missionId),
			toTaskStatus(event.taskStatus()),
			event.errorCode(),
			now
		);
	}

	private boolean isFinalEvent(ControlPcTaskEvent event) {
		if (!StringUtils.hasText(event.taskStatus())) {
			return false;
		}
		String status = event.taskStatus().toUpperCase();
		return COMPLETED_STATUSES.contains(status)
			|| FAILED_STATUSES.contains(status)
			|| CANCELED_STATUSES.contains(status)
			|| SAFETY_STOP_STATUSES.contains(status);
	}

	private boolean isSafetyStopEvent(ControlPcTaskEvent event) {
		return SAFETY_STOP_STATUSES.contains(normalizeTaskStatus(event));
	}

	private boolean isMissionlessHwError(ControlPcTaskEvent event) {
		return "HW_ERROR".equals(normalizeTaskStatus(event))
			&& event.missionId() == null
			&& !StringUtils.hasText(event.controlRequestId())
			&& StringUtils.hasText(event.robotId());
	}

	private boolean isGlobalRobotStatusEvent(ControlPcTaskEvent event) {
		if (event.missionId() != null && event.missionId() != 0L) {
			return false;
		}
		String status = normalizeTaskStatus(event);
		return StringUtils.hasText(event.robotId()) && ("READY".equals(status) || "IDLE".equals(status));
	}

	private void publishGlobalRobotStatusIfNeeded(ControlPcTaskEvent event, OffsetDateTime now) {
		if (!isGlobalRobotStatusEvent(event)) {
			return;
		}
		StaffRobotStatusEventPayload payload = toStaffRobotStatusPayload(event, now);
		GlobalRobotStatusPublishSnapshot snapshot = GlobalRobotStatusPublishSnapshot.from(payload);
		GlobalRobotStatusPublishSnapshot previous =
			lastGlobalRobotStatusPublishedSnapshotByRobotId.get(event.robotId());
		if (snapshot.equals(previous)) {
			return;
		}
		if (staffRobotWebSocketPublisher.publishStatusChanged(payload)) {
			lastGlobalRobotStatusPublishedSnapshotByRobotId.put(event.robotId(), snapshot);
		}
	}

	private StaffRobotStatusEventPayload toStaffRobotStatusPayload(ControlPcTaskEvent event, OffsetDateTime now) {
		RobotRuntimeStatus runtimeStatus = toRobotRuntimeStatus(event.taskStatus());
		return new StaffRobotStatusEventPayload(
			WebSocketEventType.ROBOT_STATUS_CHANGED.name(),
			event.timestampUnixMs() != null ? event.timestampUnixMs() : now.toInstant().toEpochMilli(),
			event.robotId(),
			toStaffRobotStatus(runtimeStatus),
			event.taskStatus(),
			toDisplayStatus(runtimeStatus),
			runtimeStatus != RobotRuntimeStatus.OFFLINE,
			valueFrom(event.message(), defaultGlobalRobotStatusMessage(event))
		);
	}

	private String defaultGlobalRobotStatusMessage(ControlPcTaskEvent event) {
		String status = normalizeTaskStatus(event);
		if ("READY".equals(status) || "IDLE".equals(status)) {
			return "로봇이 대기 중입니다.";
		}
		return null;
	}

	private String toStaffRobotStatus(RobotRuntimeStatus status) {
		return switch (status) {
			case ERROR -> "ERROR";
			case OFFLINE -> "OFFLINE";
			case STOPPED -> "STOPPED";
			default -> "ACTIVE";
		};
	}

	private String toDisplayStatus(RobotRuntimeStatus status) {
		return switch (status) {
			case IDLE -> "IDLE";
			case EXECUTING, RETURNING_HOME -> "BUSY";
			case ERROR -> "ERROR";
			case OFFLINE -> "OFFLINE";
			case STOPPED -> "STOPPED";
			case UNKNOWN -> "UNKNOWN";
		};
	}

	private boolean shouldUpdateRobotRuntime(
		RobotRuntimeState current,
		UpdateRobotRuntimeStateCommand next,
		ControlPcTaskEvent event,
		OffsetDateTime now
	) {
		if (current == null || isFinalEvent(event) || isSafetyStopEvent(event)) {
			return true;
		}
		if (hasImportantRobotStateChange(current, next)) {
			return true;
		}
		return isDue(current.lastSeenAt(), now, ROBOT_RUNTIME_REFRESH_INTERVAL_SECONDS);
	}

		private boolean hasImportantRobotStateChange(RobotRuntimeState current, UpdateRobotRuntimeStateCommand next) {
		return current.robotStatus() != next.robotStatus()
			|| !Objects.equals(current.currentMissionId(), next.currentMissionId())
			|| current.lastTaskStatus() != next.lastTaskStatus()
			|| !Objects.equals(current.lastErrorCode(), next.lastErrorCode());
	}

						private boolean isDue(OffsetDateTime previous, OffsetDateTime now, long intervalSeconds) {
		return previous == null || !previous.plusSeconds(intervalSeconds).isAfter(now);
	}

	private String normalizeTaskStatus(ControlPcTaskEvent event) {
		if (event == null || !StringUtils.hasText(event.taskStatus())) {
			return "";
		}
		return event.taskStatus().trim().toUpperCase();
	}

	private MissionStatus toMissionStatus(String taskStatus, MissionStatus current) {
		if (!StringUtils.hasText(taskStatus)) {
			return current;
		}
		return switch (taskStatus.toUpperCase()) {
			case "COMPLETED" -> MissionStatus.COMPLETED;
			case "FAILED", "HW_ERROR" -> MissionStatus.FAILED;
			case "CANCELED", "SAFETY_STOP" -> MissionStatus.CANCELED;
			default -> current != null ? current : MissionStatus.IN_PROGRESS;
		};
	}

	private RobotTaskStatus toTaskStatus(String taskStatus) {
		return RobotTaskStatus.from(taskStatus);
	}

	private RobotActionResult toActionResult(String taskStatus) {
		if (COMPLETED_STATUSES.contains(taskStatus != null ? taskStatus.toUpperCase() : "")) {
			return RobotActionResult.SUCCESS;
		}
		return RobotActionResult.FAIL;
	}

	private RobotRuntimeStatus toRobotRuntimeStatus(String taskStatus) {
		if (!StringUtils.hasText(taskStatus)) {
			return RobotRuntimeStatus.UNKNOWN;
		}
		String normalizedStatus = taskStatus.toUpperCase();
		if (COMPLETED_STATUSES.contains(normalizedStatus)) {
			return RobotRuntimeStatus.IDLE;
		}
		if (CANCELED_STATUSES.contains(normalizedStatus) || SAFETY_STOP_STATUSES.contains(normalizedStatus)) {
			return RobotRuntimeStatus.STOPPED;
		}
		if (FAILED_STATUSES.contains(normalizedStatus)) {
			return RobotRuntimeStatus.ERROR;
		}
		if ("IDLE".equals(normalizedStatus) || "READY".equals(normalizedStatus)) {
			return RobotRuntimeStatus.IDLE;
		}
		return RobotRuntimeStatus.UNKNOWN;
	}

	private Long toCurrentMissionId(String taskStatus, Long missionId) {
		if (COMPLETED_STATUSES.contains(taskStatus != null ? taskStatus.toUpperCase() : "")) {
			return null;
		}
		return missionId;
	}

	private RobotErrorCode toErrorCode(String errorCode) {
		if (!StringUtils.hasText(errorCode)) {
			return null;
		}
		try {
			return RobotErrorCode.valueOf(errorCode.toUpperCase());
		} catch (IllegalArgumentException e) {
			return null;
		}
	}

	private RobotRuntimeState findRobotRuntime(String robotId) {
		try {
			RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
			if (store == null) {
				return null;
			}
			return store.findByRobotId(robotId).orElse(null);
		} catch (RuntimeException e) {
			log.warn("Robot runtime 조회 실패: robotId={}", robotId, e);
			return null;
		}
	}

	private ControlPcTaskEvent disconnectedEvent(String robotId, Long missionId) {
		return new ControlPcTaskEvent(
			missionId,
			robotId,
			null,
			RobotTaskStatus.FAILED.name(),
			ROBOT_DISCONNECTED_STEP,
			null,
			ROBOT_DISCONNECTED_MESSAGE,
			ROBOT_DISCONNECTED_ERROR_CODE,
			ROBOT_DISCONNECTED_MESSAGE,
			null,
			0,
			null,
			null,
			null,
			null,
			null,
			null,
			null,
			null,
			null,
			null,
			null
		);
	}

	private boolean updateRobotRuntimeOffline(String robotId, Long missionId) {
		try {
			RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
			if (store == null || !StringUtils.hasText(robotId)) {
				return false;
			}
			store.update(new UpdateRobotRuntimeStateCommand(
				robotId,
				RobotRuntimeStatus.OFFLINE,
				missionId,
				RobotTaskStatus.FAILED,
				ROBOT_DISCONNECTED_ERROR_CODE,
				OffsetDateTime.now()
			));
			return true;
		} catch (RuntimeException e) {
			log.warn("Robot runtime OFFLINE 갱신 실패: robotId={}", robotId, e);
			return false;
		}
	}

	private <T> T valueFrom(T primary, T fallback) {
		return primary != null ? primary : fallback;
	}

	private String failureReason(ControlPcTaskEvent event) {
		return valueFrom(event.failReason(), valueFrom(event.message(), event.errorCode()));
	}

	private long timestampUnixMs(ControlPcTaskEvent event) {
		return event.timestampUnixMs() != null ? event.timestampUnixMs() : System.currentTimeMillis();
	}

	private boolean sameValue(Object left, Object right) {
		return left == null ? right == null : left.equals(right);
	}

	private record GlobalRobotStatusPublishSnapshot(
		String robotStatus,
		String taskStatus,
		String displayStatus,
		Boolean online,
		String message
	) {
		static GlobalRobotStatusPublishSnapshot from(StaffRobotStatusEventPayload payload) {
			return new GlobalRobotStatusPublishSnapshot(
				payload.robotStatus(),
				payload.taskStatus(),
				payload.displayStatus(),
				payload.online(),
				payload.message()
			);
		}
	}


}
