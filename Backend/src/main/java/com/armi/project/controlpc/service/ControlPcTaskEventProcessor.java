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
import org.springframework.util.StringUtils;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.TabletRuntimeState;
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
import com.armi.project.controlpc.store.ControlRequestMapStore;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.robotactionlog.entity.RobotActionResult;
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
	private static final long MISSION_RUNTIME_PROGRESS_INTERVAL_SECONDS = 1L;
	private static final long MISSION_RUNTIME_REFRESH_INTERVAL_SECONDS = 30L;
	private static final long MISSION_WEBSOCKET_PROGRESS_INTERVAL_SECONDS = 1L;
	public static final String ROBOT_DISCONNECTED_ERROR_CODE = "ROBOT_DISCONNECTED";
	private static final String ROBOT_DISCONNECTED_STEP = "grpc_disconnected";
	private static final String ROBOT_DISCONNECTED_MESSAGE = "로봇 제어 PC 연결이 끊겼습니다.";

	private final ObjectProvider<ControlRequestMapStore> controlRequestMapStoreProvider;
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
	private final ConcurrentMap<Long, OffsetDateTime> lastWebSocketPublishedAtByMissionId = new ConcurrentHashMap<>();
	private final ConcurrentMap<Long, MissionWebSocketPublishSnapshot> lastWebSocketPublishedSnapshotByMissionId =
		new ConcurrentHashMap<>();
	private final ConcurrentMap<String, GlobalRobotStatusPublishSnapshot> lastGlobalRobotStatusPublishedSnapshotByRobotId =
		new ConcurrentHashMap<>();
	private final ConcurrentMap<String, Long> lastMissingMissionWarnLoggedAtByRobotId = new ConcurrentHashMap<>();

	@Transactional
	public void process(ControlPcTaskEvent event) {
		OffsetDateTime now = OffsetDateTime.now();
		metricsRecorder.recordTaskEvent(event);
		ResolvedMissionContext resolved = resolveMissionContext(event);
		Long missionId = resolved.missionId();
		logMissionResolution(event, resolved);
		if (missionId == null || missionId == 0L) {
			updateRobotRuntimeState(event, null, null, now);
			publishGlobalRobotStatusIfNeeded(event, now);
			log.debug(
				"미션 WebSocket 발행 생략. reason=no_mission_id, controlRequestId={}, robotId={}, taskStatus={}",
				event.controlRequestId(),
				event.robotId(),
				event.taskStatus()
			);
			logMissingMissionContext(event);
			return;
		}

		ControlRequestMapEntry mapEntry = resolved.mapEntry();

		MissionRuntimeState currentMissionRuntime = findMissionRuntime(missionId);
		UpdateMissionRuntimeStateCommand missionCommand =
			buildMissionRuntimeCommand(event, missionId, mapEntry, currentMissionRuntime, now);
		if (shouldUpdateMissionRuntime(currentMissionRuntime, missionCommand, event, now)) {
			updateMissionRuntimeState(missionCommand);
		} else {
			log.debug(
				"미션 runtime 갱신 생략. reason=throttle_or_duplicate, missionId={}, taskStatus={}, progressPercent={}",
				missionId,
				event.taskStatus(),
				event.progressPercent()
			);
		}
		WebSocketPublishDecision webSocketDecision =
			decideMissionWebSocketPublish(currentMissionRuntime, event, missionId, now);
		if (webSocketDecision.publish()) {
			boolean published = publishMissionWebSocketEvent(event, missionId, mapEntry, now);
			if (published) {
				markWebSocketPublished(missionId, event, now);
			}
		} else {
			log.debug(
				"미션 WebSocket 발행 생략. reason={}, missionId={}, taskStatus={}, progressPercent={}",
				webSocketDecision.reason(),
				missionId,
				event.taskStatus(),
				event.progressPercent()
			);
		}

		if (isFinalEvent(event)) {
			updateFinalActionLog(event);
			updateMissionStatusInDb(event, missionId);
			updateRobotRuntimeState(event, missionId, mapEntry, now);
			updateTabletRuntimeStateOnFinal(event, missionId, mapEntry);
			clearWebSocketPublishedAt(missionId);
		}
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

	private ResolvedMissionContext resolveMissionContext(ControlPcTaskEvent event) {
		if (event.missionId() != null && event.missionId() != 0L) {
			ControlRequestMapEntry entry = lookupControlRequestMap(event.controlRequestId());
			return new ResolvedMissionContext(event.missionId(), "direct", entry);
		}
		if (!StringUtils.hasText(event.controlRequestId())) {
			return new ResolvedMissionContext(null, "blank_control_request_id", null);
		}
		ControlRequestMapStore store = controlRequestMapStoreProvider.getIfAvailable();
		if (store == null) {
			return new ResolvedMissionContext(null, "store_unavailable", null);
		}
		ControlRequestMapEntry entry = store.findByControlRequestId(event.controlRequestId()).orElse(null);
		if (entry == null) {
			return new ResolvedMissionContext(null, "map_miss", null);
		}
		return new ResolvedMissionContext(entry.missionId(), "map_hit", entry);
	}

	private ControlRequestMapEntry lookupControlRequestMap(String controlRequestId) {
		if (!StringUtils.hasText(controlRequestId)) {
			return null;
		}
		ControlRequestMapStore store = controlRequestMapStoreProvider.getIfAvailable();
		if (store == null) {
			return null;
		}
		return store.findByControlRequestId(controlRequestId).orElse(null);
	}

	private void logMissionResolution(ControlPcTaskEvent event, ResolvedMissionContext resolved) {
		if (resolved.missionId() != null && isImportantTaskEvent(event)) {
			String robotId = event.robotId() != null ? event.robotId() : "unknown";
			long now = System.currentTimeMillis();
			Long lastLoggedAt = lastMissingMissionWarnLoggedAtByRobotId.get(robotId + ":resolution_info");
			if (lastLoggedAt == null || now - lastLoggedAt > 3000) {
				log.info(
					"Control PC missionId 해석 완료. source={}, missionId={}, controlRequestId={}, taskStatus={}",
					resolved.source(),
					resolved.missionId(),
					event.controlRequestId(),
					event.taskStatus()
				);
				lastMissingMissionWarnLoggedAtByRobotId.put(robotId + ":resolution_info", now);
			}
			return;
		}
		if (resolved.missionId() == null && shouldWarnMissingMissionContext(event)) {
			String robotId = event.robotId() != null ? event.robotId() : "unknown";
			long now = System.currentTimeMillis();
			Long lastLoggedAt = lastMissingMissionWarnLoggedAtByRobotId.get(robotId + ":resolution");
			if (lastLoggedAt == null || now - lastLoggedAt > 3000) {
				log.warn(
					"Control PC missionId 해석 실패. source={}, controlRequestId={}, robotId={}, taskStatus={}",
					resolved.source(),
					event.controlRequestId(),
					event.robotId(),
					event.taskStatus()
				);
				lastMissingMissionWarnLoggedAtByRobotId.put(robotId + ":resolution", now);
			}
			return;
		}
		log.debug(
			"Control PC missionId 해석 완료. source={}, missionId={}, controlRequestId={}, taskStatus={}",
			resolved.source(),
			resolved.missionId(),
			event.controlRequestId(),
			event.taskStatus()
		);
	}

	private MissionRuntimeState findMissionRuntime(Long missionId) {
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return null;
		}
		Optional<MissionRuntimeState> current = store.findByMissionId(missionId);
		return current != null ? current.orElse(null) : null;
	}

	private UpdateMissionRuntimeStateCommand buildMissionRuntimeCommand(
		ControlPcTaskEvent event,
		Long missionId,
		ControlRequestMapEntry mapEntry,
		MissionRuntimeState current,
		OffsetDateTime now
	) {
		return new UpdateMissionRuntimeStateCommand(
			missionId,
			valueFrom(mapEntry != null ? mapEntry.requestId() : null, current != null ? current.requestId() : null),
			valueFrom(mapEntry != null ? mapEntry.sessionId() : null, current != null ? current.sessionId() : null),
			valueFrom(mapEntry != null ? mapEntry.patientId() : null, current != null ? current.patientId() : null),
			valueFrom(mapEntry != null ? mapEntry.tabletId() : null, current != null ? current.tabletId() : null),
			valueFrom(mapEntry != null ? mapEntry.bedStationId() : null, current != null ? current.bedStationId() : null),
			valueFrom(
				event.robotId(),
				valueFrom(mapEntry != null ? mapEntry.robotId() : null, current != null ? current.robotId() : null)
			),
			current != null ? current.intent() : null,
			toMissionStatus(event.taskStatus(), current != null ? current.missionStatus() : MissionStatus.IN_PROGRESS),
			current != null ? current.requestedTarget() : null,
			event.currentStep(),
			event.progressPercent(),
			null,
			current != null ? current.stepList() : null,
			toTaskStatus(event.taskStatus()),
			event.message(),
			event.errorCode(),
			event.retryCount(),
			failureReason(event),
			now
		);
	}

	private void updateMissionRuntimeState(UpdateMissionRuntimeStateCommand command) {
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			log.debug(
				"미션 runtime 갱신 생략. reason=store_unavailable, missionId={}, taskStatus={}",
				command.missionId(),
				command.taskStatus()
			);
			return;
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
	}

	private boolean publishMissionWebSocketEvent(
		ControlPcTaskEvent event,
		Long missionId,
		ControlRequestMapEntry mapEntry,
		OffsetDateTime now
	) {
		try {
			String normalizedStatus = StringUtils.hasText(event.taskStatus()) ? event.taskStatus().toUpperCase() : "";
			String tabletId = resolveTabletId(missionId, mapEntry);
			if (CANCELED_STATUSES.contains(normalizedStatus)) {
				MissionCanceledEventPayload payload = new MissionCanceledEventPayload(
					"MISSION_CANCELED",
					timestampUnixMs(event),
					event.controlRequestId(),
					missionId,
					mapEntry != null ? mapEntry.requestId() : null,
					mapEntry != null ? mapEntry.sessionId() : null,
					tabletId,
					valueFrom(event.robotId(), mapEntry != null ? mapEntry.robotId() : null),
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
				return missionPublished && tabletPublished;
			}
			MappedMissionWebSocketEvent mapped = webSocketMapper.toMissionWebSocketEvent(
				withResolvedEventContext(event, missionId, mapEntry)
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
			return missionPublished && tabletPublished;
		} catch (RuntimeException e) {
			log.warn("WebSocket 이벤트 발행 실패: missionId={}", missionId, e);
			return false;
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

	private ControlPcTaskEvent withResolvedEventContext(ControlPcTaskEvent event, Long missionId, ControlRequestMapEntry mapEntry) {
		Long resolvedMissionId = event.missionId() != null && event.missionId() != 0L ? event.missionId() : missionId;
		String resolvedRobotId = StringUtils.hasText(event.robotId())
			? event.robotId()
			: mapEntry != null ? mapEntry.robotId() : null;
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

	private void updateFinalActionLog(ControlPcTaskEvent event) {
		if (!StringUtils.hasText(event.controlRequestId())) {
			log.debug(
				"로봇 액션 로그 최종 갱신 생략. reason=blank_control_request_id, taskStatus={}",
				event.taskStatus()
			);
			return;
		}
		RobotActionLogRepository repository = robotActionLogRepositoryProvider.getIfAvailable();
		if (repository == null) {
			log.debug(
				"로봇 액션 로그 최종 갱신 생략. reason=repository_unavailable, controlRequestId={}",
				event.controlRequestId()
			);
			return;
		}
		Optional<com.armi.project.domain.robotactionlog.entity.RobotActionLog> actionLogOptional =
			repository.findByControlRequestId(event.controlRequestId());
		if (actionLogOptional.isEmpty()) {
			log.warn(
				"로봇 액션 로그 최종 갱신 생략. reason=action_log_not_found, controlRequestId={}, taskStatus={}",
				event.controlRequestId(),
				event.taskStatus()
			);
			return;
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
	}

	private void updateMissionStatusInDb(ControlPcTaskEvent event, Long missionId) {
		try {
			Mission mission = missionService.getMission(missionId);
			if (mission.getMissionStatus().isTerminal()) {
				log.debug(
					"미션 DB 최종 상태 반영 생략. reason=already_terminal, missionId={}, current={}, taskStatus={}",
					missionId,
					mission.getMissionStatus(),
					event.taskStatus()
				);
				return;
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
		} catch (RuntimeException e) {
			log.warn("Mission DB 상태 갱신 실패: missionId={}", missionId, e);
		}
	}

	private void updateTabletRuntimeStateOnFinal(ControlPcTaskEvent event, Long missionId, ControlRequestMapEntry mapEntry) {
		try {
			TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
			if (store == null) {
				log.debug(
					"태블릿 runtime 최종 갱신 생략. reason=store_unavailable, missionId={}",
					missionId
				);
				return;
			}
			String tabletId = resolveTabletId(missionId, mapEntry);
			if (!StringUtils.hasText(tabletId)) {
				log.debug(
					"태블릿 runtime 최종 갱신 생략. reason=blank_tablet_id, missionId={}",
					missionId
				);
				return;
			}
			TabletRuntimeState current = store.findByTabletId(tabletId).orElse(null);
			if (current != null && !missionId.equals(current.missionId())) {
				log.debug(
					"태블릿 runtime 최종 갱신 생략. reason=mission_mismatch, missionId={}, tabletId={}, currentMissionId={}",
					missionId,
					tabletId,
					current.missionId()
				);
				return;
			}
			OffsetDateTime updatedAt = OffsetDateTime.now();
			store.update(new UpdateTabletRuntimeStateCommand(
				tabletId,
				current == null ? (mapEntry != null ? mapEntry.patientId() : null) : current.patientId(),
				current == null ? (mapEntry != null ? mapEntry.bedStationId() : null) : current.bedStationId(),
				current == null ? null : current.robotId(),
				current == null ? (mapEntry != null ? mapEntry.sessionId() : null) : current.sessionId(),
				null,
				current == null ? null : current.nurseCallId(),
				current == null || current.hasActiveSession(),
				false,
				current != null && current.hasActiveNurseCall(),
				updatedAt
			));
			log.debug(
				"태블릿 runtime 최종 갱신 완료. missionId={}, tabletId={}, taskStatus={}",
				missionId,
				tabletId,
				event.taskStatus()
			);
		} catch (RuntimeException e) {
			log.warn("Tablet runtime 상태 갱신 실패: missionId={}", missionId, e);
		}
	}

	private String resolveTabletId(Long missionId, ControlRequestMapEntry mapEntry) {
		if (mapEntry != null && StringUtils.hasText(mapEntry.tabletId())) {
			return mapEntry.tabletId();
		}
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null || missionId == null) {
			return null;
		}
		return store.findByMissionId(missionId).map(MissionRuntimeState::tabletId).orElse(null);
	}

	private void updateRobotRuntimeState(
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
				return;
			}
			String robotId = valueFrom(event.robotId(), mapEntry != null ? mapEntry.robotId() : null);
			if (!StringUtils.hasText(robotId)) {
				log.debug(
					"로봇 runtime 갱신 생략. reason=blank_robot_id, missionId={}, controlRequestId={}",
					missionId,
					event.controlRequestId()
				);
				return;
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
				return;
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
		} catch (RuntimeException e) {
			log.warn("Robot runtime 상태 갱신 실패: missionId={}, controlRequestId={}",
				missionId,
				event.controlRequestId(),
				e
			);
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

	private boolean isImportantTaskEvent(ControlPcTaskEvent event) {
		return isFinalEvent(event) || isSafetyStopEvent(event);
	}

	private boolean isRobotIdleHeartbeat(ControlPcTaskEvent event) {
		String status = normalizeTaskStatus(event);
		return ("IDLE".equals(status) || "READY".equals(status))
			&& (event.missionId() == null || event.missionId() == 0L)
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

	private boolean shouldUpdateMissionRuntime(
		MissionRuntimeState current,
		UpdateMissionRuntimeStateCommand next,
		ControlPcTaskEvent event,
		OffsetDateTime now
	) {
		if (current == null || isFinalEvent(event) || isSafetyStopEvent(event)) {
			return true;
		}
		if (hasImportantMissionStateChange(current, next)) {
			return true;
		}
		if (isProgressOnlyChange(current, next) || isMessageOnlyChange(current, next)) {
			return isDue(current.updatedAt(), now, MISSION_RUNTIME_PROGRESS_INTERVAL_SECONDS);
		}
		if (isSameMissionRuntime(current, next)) {
			return isDue(current.updatedAt(), now, MISSION_RUNTIME_REFRESH_INTERVAL_SECONDS);
		}
		return true;
	}

	private WebSocketPublishDecision decideMissionWebSocketPublish(
		MissionRuntimeState current,
		ControlPcTaskEvent event,
		Long missionId,
		OffsetDateTime now
	) {
		MissionWebSocketPublishSnapshot lastPublishedSnapshot =
			lastWebSocketPublishedSnapshotByMissionId.get(missionId);
		if (lastPublishedSnapshot == null) {
			return new WebSocketPublishDecision(true, "first_publish");
		}
		if (hasImportantWebSocketChange(lastPublishedSnapshot, event)) {
			return new WebSocketPublishDecision(true, "important_change");
		}
		if (!Objects.equals(lastPublishedSnapshot.progressPercent(), event.progressPercent())) {
			if (shouldPublishByWebSocketThrottle(missionId, now)) {
				return new WebSocketPublishDecision(true, "progress_throttle_due");
			}
			return new WebSocketPublishDecision(false, "progress_throttled");
		}
		return new WebSocketPublishDecision(false, "duplicate");
	}

	private boolean shouldPublishByWebSocketThrottle(Long missionId, OffsetDateTime now) {
		OffsetDateTime lastPublishedAt = lastWebSocketPublishedAtByMissionId.get(missionId);
		return isDue(lastPublishedAt, now, MISSION_WEBSOCKET_PROGRESS_INTERVAL_SECONDS);
	}

	private void markWebSocketPublished(Long missionId, ControlPcTaskEvent event, OffsetDateTime now) {
		lastWebSocketPublishedAtByMissionId.put(missionId, now);
		lastWebSocketPublishedSnapshotByMissionId.put(missionId, toWebSocketPublishSnapshot(missionId, event));
	}

	private void clearWebSocketPublishedAt(Long missionId) {
		lastWebSocketPublishedAtByMissionId.remove(missionId);
		lastWebSocketPublishedSnapshotByMissionId.remove(missionId);
	}

	private boolean hasImportantRobotStateChange(RobotRuntimeState current, UpdateRobotRuntimeStateCommand next) {
		return current.robotStatus() != next.robotStatus()
			|| !Objects.equals(current.currentMissionId(), next.currentMissionId())
			|| current.lastTaskStatus() != next.lastTaskStatus()
			|| !Objects.equals(current.lastErrorCode(), next.lastErrorCode());
	}

	private boolean hasImportantMissionStateChange(MissionRuntimeState current, UpdateMissionRuntimeStateCommand next) {
		return current.missionStatus() != next.missionStatus()
			|| current.taskStatus() != next.taskStatus()
			|| !Objects.equals(current.currentStep(), next.currentStep())
			|| !Objects.equals(current.errorCode(), next.errorCode())
			|| !Objects.equals(current.failReason(), next.failReason())
			|| !Objects.equals(current.retryCount(), next.retryCount());
	}

	private boolean hasImportantWebSocketChange(MissionRuntimeState current, ControlPcTaskEvent event) {
		return current.taskStatus() != toTaskStatus(event.taskStatus())
			|| !Objects.equals(current.currentStep(), event.currentStep())
			|| !Objects.equals(current.errorCode(), event.errorCode())
			|| !Objects.equals(current.retryCount(), event.retryCount());
	}

	private boolean hasImportantWebSocketChange(
		MissionWebSocketPublishSnapshot lastPublishedSnapshot,
		ControlPcTaskEvent event
	) {
		return lastPublishedSnapshot.taskStatus() != toTaskStatus(event.taskStatus())
			|| !Objects.equals(lastPublishedSnapshot.currentStep(), event.currentStep())
			|| !Objects.equals(lastPublishedSnapshot.errorCode(), event.errorCode())
			|| !Objects.equals(lastPublishedSnapshot.retryCount(), event.retryCount());
	}

	private boolean isProgressOnlyChange(MissionRuntimeState current, UpdateMissionRuntimeStateCommand next) {
		return isSameMissionRuntimeExcept(current, next, true, false)
			&& !Objects.equals(current.progressPercent(), next.progressPercent());
	}

	private boolean isMessageOnlyChange(MissionRuntimeState current, UpdateMissionRuntimeStateCommand next) {
		return isSameMissionRuntimeExcept(current, next, false, true)
			&& !Objects.equals(current.message(), next.message());
	}

	private boolean isSameMissionRuntime(MissionRuntimeState current, UpdateMissionRuntimeStateCommand next) {
		return isSameMissionRuntimeExcept(current, next, false, false)
			&& Objects.equals(current.progressPercent(), next.progressPercent())
			&& Objects.equals(current.message(), next.message());
	}

	private boolean isSameMissionRuntimeExcept(
		MissionRuntimeState current,
		UpdateMissionRuntimeStateCommand next,
		boolean ignoreProgress,
		boolean ignoreMessage
	) {
		return Objects.equals(current.robotId(), next.robotId())
			&& current.missionStatus() == next.missionStatus()
			&& Objects.equals(current.currentStep(), next.currentStep())
			&& (ignoreProgress || Objects.equals(current.progressPercent(), next.progressPercent()))
			&& current.taskStatus() == next.taskStatus()
			&& (ignoreMessage || Objects.equals(current.message(), next.message()))
			&& Objects.equals(current.errorCode(), next.errorCode())
			&& Objects.equals(current.failReason(), next.failReason())
			&& Objects.equals(current.retryCount(), next.retryCount());
	}

	private MissionWebSocketPublishSnapshot toWebSocketPublishSnapshot(Long missionId, ControlPcTaskEvent event) {
		return new MissionWebSocketPublishSnapshot(
			missionId,
			toTaskStatus(event.taskStatus()),
			event.currentStep(),
			event.progressPercent(),
			event.errorCode(),
			event.retryCount()
		);
	}

	private void logMissingMissionContext(ControlPcTaskEvent event) {
		if (isRobotIdleHeartbeat(event)) {
			return;
		}
		if (shouldWarnMissingMissionContext(event)) {
			log.warn(
				"missionId 확인 불가: controlRequestId={}, robotId={}, taskStatus={}, mission 처리 skip",
				event.controlRequestId(),
				event.robotId(),
				event.taskStatus()
			);
		} else {
			log.debug(
				"missionId 확인 불가: controlRequestId={}, robotId={}, taskStatus={}, mission 처리 skip",
				event.controlRequestId(),
				event.robotId(),
				event.taskStatus()
			);
		}
	}

	private boolean shouldWarnMissingMissionContext(ControlPcTaskEvent event) {
		String status = normalizeTaskStatus(event);
		return "EXECUTING".equals(status)
			|| FAILED_STATUSES.contains(status)
			|| CANCELED_STATUSES.contains(status)
			|| SAFETY_STOP_STATUSES.contains(status);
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

	private void updateRobotRuntimeOffline(String robotId, Long missionId) {
		try {
			RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
			if (store == null) {
				return;
			}
			store.update(new UpdateRobotRuntimeStateCommand(
				robotId,
				RobotRuntimeStatus.OFFLINE,
				missionId,
				RobotTaskStatus.FAILED,
				ROBOT_DISCONNECTED_ERROR_CODE,
				OffsetDateTime.now()
			));
		} catch (RuntimeException e) {
			log.warn("Robot runtime OFFLINE 갱신 실패: robotId={}", robotId, e);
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

	private record MissionWebSocketPublishSnapshot(
		Long missionId,
		RobotTaskStatus taskStatus,
		String currentStep,
		Integer progressPercent,
		String errorCode,
		Integer retryCount
	) {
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

	private record ResolvedMissionContext(
		Long missionId,
		String source,
		ControlRequestMapEntry mapEntry
	) {
	}

	private record WebSocketPublishDecision(
		boolean publish,
		String reason
	) {
	}
}
