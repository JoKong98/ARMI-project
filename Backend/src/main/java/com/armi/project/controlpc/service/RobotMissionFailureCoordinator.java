package com.armi.project.controlpc.service;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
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
import com.armi.project.common.websocket.dto.payload.MissionFailedEventPayload;
import com.armi.project.common.websocket.dto.payload.StaffRobotStatusEventPayload;
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
import com.armi.project.common.websocket.publisher.StaffRobotWebSocketPublisher;
import com.armi.project.common.websocket.publisher.TabletWebSocketPublisher;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.robotactionlog.entity.RobotActionLog;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;
import com.armi.project.domain.robotactionlog.repository.RobotActionLogRepository;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Service
@RequiredArgsConstructor
@Slf4j
public class RobotMissionFailureCoordinator {

	static final String TIMEOUT_ERROR_CODE = "ROBOT_MISSION_TIMEOUT";
	static final String TIMEOUT_FAIL_REASON = "로봇 작업이 제한 시간 내 완료되지 않았습니다.";
	static final String HW_ERROR_FAIL_REASON = "로봇 하드웨어 오류가 발생했습니다.";
	private static final String SOURCE_TIMEOUT = "TIMEOUT";
	private static final String SOURCE_MISSIONLESS_HW_ERROR = "MISSIONLESS_HW_ERROR";
	private static final String SOURCE_MANUAL = "MANUAL";
	private static final String EVENT_TYPE_MISSION_FAILED = "MISSION_FAILED";

	private static final Set<Intent> ROBOT_OPERATION_INTENTS = Set.of(
		Intent.DELIVER_OBJECT,
		Intent.RETURN_OBJECT_TO_ORIGIN,
		Intent.RETURN_HOME
	);
	private static final Set<MissionStatus> FAILABLE_ROBOT_STATUSES =
		Set.of(MissionStatus.READY, MissionStatus.IN_PROGRESS);

	private final MissionRepository missionRepository;
	private final RobotActionLogRepository robotActionLogRepository;
	private final ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;
	private final ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;
	private final MissionWebSocketPublisher missionWebSocketPublisher;
	private final TabletWebSocketPublisher tabletWebSocketPublisher;
	private final StaffRobotWebSocketPublisher staffRobotWebSocketPublisher;
	private final MissionWebSocketPublishGate missionWebSocketPublishGate;
	private final RobotMissionFailureLogGate logGate;

	@Transactional
	public RobotMissionFailureResult failTimedOutMission(Mission mission, OffsetDateTime now) {
		String robotId = resolveRobotId(mission.getMissionId());
		ControlPcTaskEvent event = new ControlPcTaskEvent(
			mission.getMissionId(),
			robotId,
			TaskType.ROBOT_ACTION.name(),
			RobotTaskStatus.FAILED.name(),
			"mission_timeout",
			null,
			TIMEOUT_FAIL_REASON,
			TIMEOUT_ERROR_CODE,
			TIMEOUT_FAIL_REASON,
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
		return failRobotMission(mission, robotId, event, TIMEOUT_FAIL_REASON, TIMEOUT_ERROR_CODE, now, false,
			SOURCE_TIMEOUT);
	}

	@Transactional
	public RobotMissionFailureResult failActiveRobotMissionByHwError(String robotId, ControlPcTaskEvent event) {
		if (!StringUtils.hasText(robotId)) {
			return RobotMissionFailureResult.noTarget();
		}
		Optional<Mission> target = findActiveRobotMission(robotId);
		if (target.isEmpty()) {
			if (logGate.shouldLogNoActiveMissionForHwError(robotId, event.errorCode(), System.currentTimeMillis())) {
				log.warn("HW_ERROR_NO_ACTIVE_ROBOT_MISSION_FOUND. robotId={}, errorCode={}", robotId, event.errorCode());
			}
			return RobotMissionFailureResult.noTarget();
		}
		String errorCode = StringUtils.hasText(event.errorCode()) ? event.errorCode() : RobotTaskStatus.HW_ERROR.name();
		return failRobotMission(target.get(), robotId, event, HW_ERROR_FAIL_REASON, errorCode, OffsetDateTime.now(), true,
			SOURCE_MISSIONLESS_HW_ERROR);
	}

	@Transactional
	public RobotMissionFailureResult failRobotMission(
		Long missionId,
		String robotId,
		String reason,
		String errorCode,
		RobotTaskStatus taskStatus
	) {
		Optional<Mission> mission = missionRepository.findById(missionId);
		if (mission.isEmpty()) {
			return RobotMissionFailureResult.noTarget();
		}
		ControlPcTaskEvent event = new ControlPcTaskEvent(
			missionId, robotId, TaskType.ROBOT_ACTION.name(), taskStatus.name(), null, null, reason, errorCode, reason,
			null, 0, null, null, null, null, null, null, null, null, null, null, null
		);
		return failRobotMission(mission.get(), robotId, event, reason, errorCode, OffsetDateTime.now(), false,
			SOURCE_MANUAL);
	}

	private Optional<Mission> findActiveRobotMission(String robotId) {
		RobotRuntimeState runtimeState = findRobotRuntime(robotId);
		if (runtimeState != null && runtimeState.currentMissionId() != null) {
			Optional<Mission> mission = missionRepository.findById(runtimeState.currentMissionId());
			if (mission.filter(this::isFailableRobotMission).isPresent()) {
				return mission;
			}
		}
		List<Mission> missions = missionRepository.findActiveRobotMissionsByRobotId(
			robotId,
			TaskType.ROBOT_ACTION,
			ROBOT_OPERATION_INTENTS,
			FAILABLE_ROBOT_STATUSES
		);
		return missions.stream().filter(this::isFailableRobotMission).findFirst();
	}

	private RobotMissionFailureResult failRobotMission(
		Mission mission,
		String robotId,
		ControlPcTaskEvent event,
		String failReason,
		String errorCode,
		OffsetDateTime now,
		boolean publishStaffRobotStatus,
		String source
	) {
		long startedAtMs = System.currentTimeMillis();
		Long missionId = mission.getMissionId();
		if (mission.getMissionStatus().isTerminal()) {
			if (log.isDebugEnabled()) {
				log.debug(
					"ROBOT_MISSION_FAILED_TRANSITION_NOOP. source={}, missionId={}, robotId={}, errorCode={}, reason={}",
					source,
					missionId,
					robotId,
					errorCode,
					"already_terminal"
				);
			}
			return RobotMissionFailureResult.alreadyTerminal(missionId);
		}
		if (!isFailableRobotMission(mission)) {
			log.warn(
				"ROBOT_MISSION_FAILURE_SKIPPED. source={}, reason=not_robot_operation, missionId={}, taskType={}, intent={}, status={}",
				source,
				missionId,
				mission.getTaskType(),
				mission.getIntent(),
				mission.getMissionStatus()
			);
			return RobotMissionFailureResult.noOp(missionId);
		}

		boolean transitionApplied = false;
		boolean dbFailed = false;
		try {
			transitionApplied = missionRepository.failActiveRobotMission(
				missionId,
				TaskType.ROBOT_ACTION,
				ROBOT_OPERATION_INTENTS,
				FAILABLE_ROBOT_STATUSES,
				MissionStatus.FAILED,
				failReason,
				now
			) == 1;
			if (transitionApplied) {
				log.info(
					"ROBOT_MISSION_FAILED_TRANSITION_APPLIED. source={}, missionId={}, robotId={}, errorCode={}, failReason={}",
					source,
					missionId,
					robotId,
					errorCode,
					failReason
				);
			}
		} catch (RuntimeException e) {
			dbFailed = true;
			if (logGate.shouldLogDbTransitionFailure(missionId, source, System.currentTimeMillis())) {
				log.error(
					"ROBOT_MISSION_FAILED_DB_TRANSITION_FAILED. source={}, missionId={}, robotId={}, errorCode={}",
					source,
					missionId,
					robotId,
					errorCode,
					e
				);
			}
		}

		if (!transitionApplied && !dbFailed) {
			if (log.isDebugEnabled()) {
				log.debug(
					"ROBOT_MISSION_FAILED_TRANSITION_NOOP. source={}, missionId={}, robotId={}, errorCode={}, reason={}",
					source,
					missionId,
					robotId,
					errorCode,
					"already_terminal_or_not_target"
				);
			}
			return RobotMissionFailureResult.noOp(missionId);
		}

		RobotMissionFailureResult.SideEffectResults sideEffects =
			runSideEffects(mission, robotId, event, failReason, errorCode, now, publishStaffRobotStatus, source);
		RobotMissionFailureResult result =
			new RobotMissionFailureResult(missionId, transitionApplied, false, dbFailed, sideEffects);
		logProcessCompleted(source, result, robotId, startedAtMs);
		return result;
	}

	private RobotMissionFailureResult.SideEffectResults runSideEffects(
		Mission mission,
		String robotId,
		ControlPcTaskEvent event,
		String failReason,
		String errorCode,
		OffsetDateTime now,
		boolean publishStaffRobotStatus,
		String source
	) {
		MissionRuntimeState missionRuntime = findMissionRuntime(mission.getMissionId());
		String resolvedRobotId = valueFrom(robotId, missionRuntime == null ? null : missionRuntime.robotId());
		String tabletId = valueFrom(missionRuntime == null ? null : missionRuntime.tabletId(),
			findTabletId(mission.getMissionId()));
		ControlPcTaskEvent resolvedEvent = withResolvedContext(event, mission.getMissionId(), resolvedRobotId, errorCode,
			failReason);

		boolean missionRuntimeUpdated = updateMissionRuntime(mission, missionRuntime, resolvedEvent, tabletId, now,
			source);
		boolean tabletRuntimeCleaned = cleanupTabletRuntime(tabletId, mission, missionRuntime, now, source);
		boolean robotRuntimeUpdated = updateRobotRuntime(resolvedRobotId, mission.getMissionId(), resolvedEvent, now,
			source);
		boolean missionWebSocketPublished = publishMissionWebSocket(mission, resolvedRobotId, resolvedEvent, failReason,
			source);
		boolean tabletWebSocketPublished = publishTabletWebSocket(tabletId, resolvedEvent, failReason, source);
		boolean staffRobotWebSocketPublished = publishStaffRobotStatus
			&& publishStaffRobotStatus(resolvedRobotId, resolvedEvent, failReason, source);

		return new RobotMissionFailureResult.SideEffectResults(
			missionRuntimeUpdated,
			tabletRuntimeCleaned,
			robotRuntimeUpdated,
			missionWebSocketPublished,
			tabletWebSocketPublished,
			staffRobotWebSocketPublished
		);
	}

	private boolean updateMissionRuntime(
		Mission mission,
		MissionRuntimeState current,
		ControlPcTaskEvent event,
		String tabletId,
		OffsetDateTime now,
		String source
	) {
		try {
			MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
			if (store == null) {
				return false;
			}
			store.update(new UpdateMissionRuntimeStateCommand(
				mission.getMissionId(),
				valueFrom(mission.getRequestId(), current == null ? null : current.requestId()),
				valueFrom(mission.getSessionId(), current == null ? null : current.sessionId()),
				current == null ? null : current.patientId(),
				tabletId,
				current == null ? null : current.bedStationId(),
				event.robotId(),
				mission.getIntent(),
				MissionStatus.FAILED,
				current == null ? null : current.requestedTarget(),
				event.currentStep(),
				event.progressPercent(),
				null,
				current == null ? null : current.stepList(),
				RobotTaskStatus.from(event.taskStatus()),
				event.message(),
				event.errorCode(),
				event.retryCount(),
				event.failReason(),
				now
			));
			if (log.isDebugEnabled()) {
				log.debug(
					"ROBOT_MISSION_FAILURE_REDIS_MISSION_UPDATED. source={}, missionId={}, errorCode={}",
					source,
					mission.getMissionId(),
					event.errorCode()
				);
			}
			return true;
		} catch (RuntimeException e) {
			String redisKey = "mission_state:" + mission.getMissionId();
			if (logGate.shouldLogSideEffectFailure("redis_mission_update", redisKey, System.currentTimeMillis())) {
				log.warn(
					"ROBOT_MISSION_FAILURE_REDIS_MISSION_UPDATE_FAILED. source={}, missionId={}, redisKey={}, errorCode={}",
					source,
					mission.getMissionId(),
					redisKey,
					event.errorCode(),
					e
				);
			}
			return false;
		}
	}

	private boolean cleanupTabletRuntime(
		String tabletId,
		Mission mission,
		MissionRuntimeState missionRuntime,
		OffsetDateTime now,
		String source
	) {
		if (!StringUtils.hasText(tabletId)) {
			return false;
		}
		try {
			TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
			if (store == null) {
				return false;
			}
			TabletRuntimeState current = store.findByTabletId(tabletId).orElse(null);
			if (current != null && !mission.getMissionId().equals(current.missionId())) {
				return false;
			}
			store.update(new UpdateTabletRuntimeStateCommand(
				tabletId,
				current != null ? current.patientId() : missionRuntime == null ? null : missionRuntime.patientId(),
				current != null ? current.bedStationId() : missionRuntime == null ? null : missionRuntime.bedStationId(),
				current != null ? current.robotId() : missionRuntime == null ? null : missionRuntime.robotId(),
				current != null ? current.sessionId() : mission.getSessionId(),
				null,
				current == null ? null : current.nurseCallId(),
				current == null || current.hasActiveSession(),
				false,
				current != null && current.hasActiveNurseCall(),
				now
			));
			if (log.isDebugEnabled()) {
				log.debug(
					"ROBOT_MISSION_FAILURE_TABLET_RUNTIME_CLEARED. source={}, missionId={}, tabletId={}",
					source,
					mission.getMissionId(),
					tabletId
				);
			}
			return true;
		} catch (RuntimeException e) {
			String redisKey = "tablet_runtime:" + tabletId;
			if (logGate.shouldLogSideEffectFailure("tablet_runtime_clear", redisKey, System.currentTimeMillis())) {
				log.warn(
					"ROBOT_MISSION_FAILURE_TABLET_RUNTIME_CLEAR_FAILED. source={}, missionId={}, tabletId={}",
					source,
					mission.getMissionId(),
					tabletId,
					e
				);
			}
			return false;
		}
	}

	private boolean updateRobotRuntime(
		String robotId,
		Long missionId,
		ControlPcTaskEvent event,
		OffsetDateTime now,
		String source
	) {
		if (!StringUtils.hasText(robotId)) {
			return false;
		}
		try {
			RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
			if (store == null) {
				return false;
			}
			store.update(new UpdateRobotRuntimeStateCommand(
				robotId,
				RobotRuntimeStatus.ERROR,
				missionId,
				RobotTaskStatus.from(event.taskStatus()),
				event.errorCode(),
				now
			));
			if (SOURCE_MISSIONLESS_HW_ERROR.equals(source)) {
				log.info(
					"ROBOT_STATUS_MARKED_ERROR. robotId={}, missionId={}, lastTaskStatus={}, lastErrorCode={}, source={}",
					robotId,
					missionId,
					RobotTaskStatus.from(event.taskStatus()),
					event.errorCode(),
					source
				);
			} else if (log.isDebugEnabled()) {
				log.debug(
					"ROBOT_STATUS_MARKED_ERROR. robotId={}, missionId={}, lastTaskStatus={}, lastErrorCode={}, source={}",
					robotId,
					missionId,
					RobotTaskStatus.from(event.taskStatus()),
					event.errorCode(),
					source
				);
			}
			return true;
		} catch (RuntimeException e) {
			String redisKey = "robot_status:" + robotId;
			if (logGate.shouldLogSideEffectFailure("robot_status_error_update", redisKey, System.currentTimeMillis())) {
				log.warn(
					"ROBOT_STATUS_ERROR_UPDATE_FAILED. source={}, robotId={}, missionId={}, lastTaskStatus={}, lastErrorCode={}",
					source,
					robotId,
					missionId,
					RobotTaskStatus.from(event.taskStatus()),
					event.errorCode(),
					e
				);
			}
			return false;
		}
	}

	private boolean publishMissionWebSocket(
		Mission mission,
		String robotId,
		ControlPcTaskEvent event,
		String failReason,
		String source
	) {
		try {
			OffsetDateTime now = OffsetDateTime.now();
			MissionPublishDecision decision = missionWebSocketPublishGate.decide(event, mission.getMissionId(), now);
			if (!decision.publish()) {
				if (log.isDebugEnabled()) {
					log.debug(
						"ROBOT_MISSION_FAILURE_WS_DEDUP_SKIPPED. missionId={}, source={}, reason={}",
						mission.getMissionId(),
						source,
						decision.reason()
					);
				}
				return false;
			}
			boolean published = missionWebSocketPublisher.publishMissionFailed(
				mission.getMissionId(),
				toPayload(mission.getMissionId(), robotId, event, failReason)
			);
			if (published) {
				missionWebSocketPublishGate.markPublished(mission.getMissionId(), event, now);
				if (log.isDebugEnabled()) {
					log.debug(
						"ROBOT_MISSION_FAILURE_WS_PUBLISHED. destinationType={}, eventType={}, missionId={}, tabletId={}, robotId={}, source={}",
						"mission",
						EVENT_TYPE_MISSION_FAILED,
						mission.getMissionId(),
						null,
						robotId,
						source
					);
				}
			} else {
				logWebSocketFailure("mission", EVENT_TYPE_MISSION_FAILED, mission.getMissionId(), null, robotId, source, null);
			}
			return published;
		} catch (RuntimeException e) {
			logWebSocketFailure("mission", EVENT_TYPE_MISSION_FAILED, mission.getMissionId(), null, robotId, source, e);
			return false;
		}
	}

	private boolean publishTabletWebSocket(String tabletId, ControlPcTaskEvent event, String failReason, String source) {
		if (!StringUtils.hasText(tabletId)) {
			return false;
		}
		try {
			boolean published = tabletWebSocketPublisher.missionFailed(
				tabletId,
				toPayload(event.missionId(), event.robotId(), event, failReason)
			);
			if (published) {
				if (log.isDebugEnabled()) {
					log.debug(
						"ROBOT_MISSION_FAILURE_WS_PUBLISHED. destinationType={}, eventType={}, missionId={}, tabletId={}, robotId={}, source={}",
						"tablet",
						EVENT_TYPE_MISSION_FAILED,
						event.missionId(),
						tabletId,
						event.robotId(),
						source
					);
				}
			} else {
				logWebSocketFailure("tablet", EVENT_TYPE_MISSION_FAILED, event.missionId(), tabletId, event.robotId(),
					source, null);
			}
			return published;
		} catch (RuntimeException e) {
			logWebSocketFailure("tablet", EVENT_TYPE_MISSION_FAILED, event.missionId(), tabletId, event.robotId(),
				source, e);
			return false;
		}
	}

	private boolean publishStaffRobotStatus(String robotId, ControlPcTaskEvent event, String failReason, String source) {
		if (!StringUtils.hasText(robotId)) {
			return false;
		}
		try {
			boolean published = staffRobotWebSocketPublisher.publishStatusChanged(new StaffRobotStatusEventPayload(
				"ROBOT_STATUS_CHANGED",
				event.timestampUnixMs(),
				robotId,
				RobotRuntimeStatus.ERROR.name(),
				RobotTaskStatus.HW_ERROR.name(),
				"오류",
				true,
				failReason
			));
			if (published) {
				if (log.isDebugEnabled()) {
					log.debug(
						"ROBOT_MISSION_FAILURE_WS_PUBLISHED. destinationType={}, eventType={}, missionId={}, tabletId={}, robotId={}, source={}",
						"staff_robot",
						"ROBOT_STATUS_CHANGED",
						event.missionId(),
						null,
						robotId,
						source
					);
				}
			} else {
				logWebSocketFailure("staff_robot", "ROBOT_STATUS_CHANGED", event.missionId(), null, robotId, source, null);
			}
			return published;
		} catch (RuntimeException e) {
			logWebSocketFailure("staff_robot", "ROBOT_STATUS_CHANGED", event.missionId(), null, robotId, source, e);
			return false;
		}
	}

	private void logWebSocketFailure(
		String destinationType,
		String eventType,
		Long missionId,
		String tabletId,
		String robotId,
		String source,
		RuntimeException e
	) {
		if (!logGate.shouldLogWebSocketFailure(destinationType, missionId, eventType, System.currentTimeMillis())) {
			return;
		}
		if (e == null) {
			log.warn(
				"ROBOT_MISSION_FAILURE_WS_PUBLISH_FAILED. destinationType={}, eventType={}, missionId={}, tabletId={}, robotId={}, source={}",
				destinationType,
				eventType,
				missionId,
				tabletId,
				robotId,
				source
			);
			return;
		}
		log.warn(
			"ROBOT_MISSION_FAILURE_WS_PUBLISH_FAILED. destinationType={}, eventType={}, missionId={}, tabletId={}, robotId={}, source={}",
			destinationType,
			eventType,
			missionId,
			tabletId,
			robotId,
			source,
			e
		);
	}

	private MissionFailedEventPayload toPayload(
		Long missionId,
		String robotId,
		ControlPcTaskEvent event,
		String failReason
	) {
		return new MissionFailedEventPayload(
			"MISSION_FAILED",
			event.timestampUnixMs(),
			event.controlRequestId(),
			missionId,
			robotId,
			MissionStatus.FAILED,
			event.taskType(),
			event.taskStatus(),
			event.currentStep(),
			event.progressPercent(),
			event.message(),
			event.errorCode(),
			failReason,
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
	}

	private ControlPcTaskEvent withResolvedContext(
		ControlPcTaskEvent event,
		Long missionId,
		String robotId,
		String errorCode,
		String failReason
	) {
		return new ControlPcTaskEvent(
			missionId,
			valueFrom(event.robotId(), robotId),
			valueFrom(event.taskType(), TaskType.ROBOT_ACTION.name()),
			valueFrom(event.taskStatus(), RobotTaskStatus.FAILED.name()),
			event.currentStep(),
			event.progressPercent(),
			valueFrom(event.message(), failReason),
			errorCode,
			failReason,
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

	private MissionRuntimeState findMissionRuntime(Long missionId) {
		try {
			MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
			return store == null ? null : store.findByMissionId(missionId).orElse(null);
		} catch (RuntimeException e) {
			log.warn("ROBOT_MISSION_RUNTIME_LOOKUP_FAILED. missionId={}", missionId, e);
			return null;
		}
	}

	private RobotRuntimeState findRobotRuntime(String robotId) {
		try {
			RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
			return store == null ? null : store.findByRobotId(robotId).orElse(null);
		} catch (RuntimeException e) {
			log.warn("ROBOT_RUNTIME_LOOKUP_FAILED. robotId={}", robotId, e);
			return null;
		}
	}

	private String resolveRobotId(Long missionId) {
		return robotActionLogRepository.findTopByMissionIdAndRobotIdIsNotNullOrderByCreatedAtDesc(missionId)
			.map(RobotActionLog::getRobotId)
			.orElse(null);
	}

	private String findTabletId(Long missionId) {
		return missionRepository.findSessionTabletIdByMissionId(missionId).orElse(null);
	}

	private boolean isFailableRobotMission(Mission mission) {
		return mission.getTaskType() == TaskType.ROBOT_ACTION
			&& ROBOT_OPERATION_INTENTS.contains(mission.getIntent())
			&& FAILABLE_ROBOT_STATUSES.contains(mission.getMissionStatus());
	}

	private void logProcessCompleted(
		String source,
		RobotMissionFailureResult result,
		String robotId,
		long startedAtMs
	) {
		RobotMissionFailureResult.SideEffectResults sideEffects = result.sideEffectResults();
		long elapsedMs = Math.max(0L, System.currentTimeMillis() - startedAtMs);
		log.info(
			"ROBOT_MISSION_FAILURE_PROCESS_COMPLETED. source={}, missionId={}, robotId={}, transitionApplied={}, alreadyTerminal={}, dbFailed={}, redisMission={}, redisTablet={}, redisRobot={}, wsMission={}, wsTablet={}, wsStaffRobot={}, elapsedMs={}",
			source,
			result.missionId(),
			robotId,
			result.transitionApplied(),
			result.alreadyTerminal(),
			result.dbFailed(),
			sideEffects.missionRuntimeUpdated(),
			sideEffects.tabletRuntimeCleaned(),
			sideEffects.robotRuntimeUpdated(),
			sideEffects.missionWebSocketPublished(),
			sideEffects.tabletWebSocketPublished(),
			sideEffects.staffRobotWebSocketPublished(),
			elapsedMs
		);
	}

	private <T> T valueFrom(T preferred, T fallback) {
		return preferred != null ? preferred : fallback;
	}
}
