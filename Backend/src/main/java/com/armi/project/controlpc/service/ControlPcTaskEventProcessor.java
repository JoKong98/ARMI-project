package com.armi.project.controlpc.service;

import java.time.OffsetDateTime;
import java.util.Set;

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
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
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
	private final MissionService missionService;
	private final ControlPcMetricsRecorder metricsRecorder;

	@Transactional
	public void process(ControlPcTaskEvent event) {
		metricsRecorder.recordTaskEvent(event);
		Long missionId = resolveMissionId(event);
		if (missionId == null || missionId == 0L) {
			updateRobotRuntimeState(event, null, null);
			log.warn(
				"missionId 확인 불가: controlRequestId={}, robotId={}, taskStatus={}, mission 처리 skip",
				event.controlRequestId(),
				event.robotId(),
				event.taskStatus()
			);
			return;
		}

		ControlRequestMapEntry mapEntry = lookupControlRequestMap(event.controlRequestId());

		updateMissionRuntimeState(event, missionId, mapEntry);
		publishMissionWebSocketEvent(event, missionId, mapEntry);

		if (isFinalEvent(event)) {
			updateFinalActionLog(event);
			updateMissionStatusInDb(event, missionId);
			updateRobotRuntimeState(event, missionId, mapEntry);
			updateTabletRuntimeStateOnFinal(event, missionId, mapEntry);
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

	private Long resolveMissionId(ControlPcTaskEvent event) {
		if (event.missionId() != null && event.missionId() != 0L) {
			return event.missionId();
		}
		ControlRequestMapEntry entry = lookupControlRequestMap(event.controlRequestId());
		return entry != null ? entry.missionId() : null;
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

	private void updateMissionRuntimeState(ControlPcTaskEvent event, Long missionId, ControlRequestMapEntry mapEntry) {
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		MissionRuntimeState current = store.findByMissionId(missionId).orElse(null);
		store.update(new UpdateMissionRuntimeStateCommand(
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
			OffsetDateTime.now()
		));
	}

	private void publishMissionWebSocketEvent(ControlPcTaskEvent event, Long missionId, ControlRequestMapEntry mapEntry) {
		try {
			String normalizedStatus = StringUtils.hasText(event.taskStatus()) ? event.taskStatus().toUpperCase() : "";
			if (CANCELED_STATUSES.contains(normalizedStatus)) {
				missionWebSocketPublisher.publishCanceled(missionId, new MissionCanceledEventPayload(
					missionId,
					mapEntry != null ? mapEntry.requestId() : null,
					mapEntry != null ? mapEntry.sessionId() : null,
					mapEntry != null ? mapEntry.tabletId() : null,
					MissionStatus.CANCELED,
					failureReason(event),
					event.message(),
					OffsetDateTime.now(),
					event.taskStatus(),
					event.currentStep(),
					event.errorCode(),
					event.retryCount()
				));
				return;
			}
			MappedMissionWebSocketEvent mapped = webSocketMapper.toMissionWebSocketEvent(
				withResolvedEventContext(event, missionId, mapEntry)
			);
			switch (mapped.eventType()) {
				case MISSION_PROGRESS -> missionWebSocketPublisher.publishMissionProgress(
					missionId, (com.armi.project.common.websocket.dto.payload.MissionProgressEventPayload) mapped.payload());
				case MISSION_COMPLETED -> missionWebSocketPublisher.publishMissionCompleted(
					missionId, (com.armi.project.common.websocket.dto.payload.MissionCompletedEventPayload) mapped.payload());
				case MISSION_FAILED -> missionWebSocketPublisher.publishMissionFailed(
					missionId, (com.armi.project.common.websocket.dto.payload.MissionFailedEventPayload) mapped.payload());
				case SAFETY_STOP -> missionWebSocketPublisher.publishSafetyStop(
					missionId, (com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload) mapped.payload());
				default -> log.warn("처리되지 않은 WebSocket 이벤트 타입: {}", mapped.eventType());
			}
		} catch (RuntimeException e) {
			log.warn("WebSocket 이벤트 발행 실패: missionId={}", missionId, e);
		}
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
			return;
		}
		RobotActionLogRepository repository = robotActionLogRepositoryProvider.getIfAvailable();
		if (repository == null) {
			return;
		}
		repository.findByControlRequestId(event.controlRequestId()).ifPresent(actionLog -> {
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
		});
	}

	private void updateMissionStatusInDb(ControlPcTaskEvent event, Long missionId) {
		try {
			Mission mission = missionService.getMission(missionId);
			if (mission.getMissionStatus().isTerminal()) {
				return;
			}
			String status = event.taskStatus() != null ? event.taskStatus().toUpperCase() : "";
			if (COMPLETED_STATUSES.contains(status)) {
				missionService.changeStatus(mission, MissionStatus.COMPLETED);
			} else if (FAILED_STATUSES.contains(status)) {
				missionService.failMission(mission, failureReason(event));
			} else if (CANCELED_STATUSES.contains(status) || SAFETY_STOP_STATUSES.contains(status)) {
				missionService.cancelMission(mission, failureReason(event));
			}
		} catch (RuntimeException e) {
			log.warn("Mission DB 상태 갱신 실패: missionId={}", missionId, e);
		}
	}

	private void updateTabletRuntimeStateOnFinal(ControlPcTaskEvent event, Long missionId, ControlRequestMapEntry mapEntry) {
		try {
			TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
			if (store == null) {
				return;
			}
			String tabletId = resolveTabletId(missionId, mapEntry);
			if (!StringUtils.hasText(tabletId)) {
				return;
			}
			TabletRuntimeState current = store.findByTabletId(tabletId).orElse(null);
			if (current != null && !missionId.equals(current.missionId())) {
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

	private void updateRobotRuntimeState(ControlPcTaskEvent event, Long missionId, ControlRequestMapEntry mapEntry) {
		try {
			RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
			if (store == null) {
				return;
			}
			String robotId = valueFrom(event.robotId(), mapEntry != null ? mapEntry.robotId() : null);
			if (!StringUtils.hasText(robotId)) {
				return;
			}
			store.update(new UpdateRobotRuntimeStateCommand(
				robotId,
				toRobotRuntimeStatus(event.taskStatus()),
				toCurrentMissionId(event.taskStatus(), missionId),
				toTaskStatus(event.taskStatus()),
				event.errorCode(),
				OffsetDateTime.now()
			));
		} catch (RuntimeException e) {
			log.warn("Robot runtime 상태 갱신 실패: missionId={}, controlRequestId={}",
				missionId,
				event.controlRequestId(),
				e
			);
		}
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
		if ("IDLE".equals(normalizedStatus)) {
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

	private boolean sameValue(Object left, Object right) {
		return left == null ? right == null : left.equals(right);
	}
}
