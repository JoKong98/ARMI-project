package com.armi.project.controlpc.service;

import java.time.OffsetDateTime;
import java.util.Optional;
import java.util.UUID;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;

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
import com.armi.project.controlpc.client.ControlPcClient;
import com.armi.project.controlpc.dto.ControlHealthResult;
import com.armi.project.controlpc.dto.ControlRequestMapEntry;
import com.armi.project.controlpc.dto.ControlSubmitResult;
import com.armi.project.controlpc.dto.ControlTaskCommand;
import com.armi.project.controlpc.dto.ControlTaskType;
import com.armi.project.controlpc.dto.EmergencyStopCommand;
import com.armi.project.controlpc.dto.EmergencyStopDispatchCommand;
import com.armi.project.controlpc.dto.RobotControlDispatchResult;
import com.armi.project.controlpc.dto.RobotTaskDispatchCommand;
import com.armi.project.controlpc.store.ControlRequestMapStore;
import com.armi.project.controlpc.policy.RobotAvailabilityPolicy;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.robotactionlog.entity.RobotActionLog;
import com.armi.project.domain.robotactionlog.entity.RobotActionResult;
import com.armi.project.domain.robotactionlog.entity.RobotActionType;
import com.armi.project.domain.robotactionlog.entity.RobotErrorCode;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;
import com.armi.project.domain.robotactionlog.repository.RobotActionLogRepository;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Service
@RequiredArgsConstructor
@Slf4j
public class RobotControlDispatchService {

	public static final String EMERGENCY_STOP_FAIL_REASON = "EMERGENCY_STOP_REQUESTED";
	public static final String EMERGENCY_STOP_ERROR_CODE = "ESTOP_TRIGGERED";
	public static final String SAFETY_STOP_TASK_STATUS = "SAFETY_STOP";
	public static final String ACTIVE_MISSION_NOT_FOUND_ERROR_CODE = "ACTIVE_MISSION_NOT_FOUND";
	public static final String CONTROL_PC_CLIENT_EXCEPTION_ERROR_CODE = "CONTROL_PC_CLIENT_EXCEPTION";
	public static final String CONTROL_PC_UNAVAILABLE_ERROR_CODE = "CONTROL_PC_UNAVAILABLE";
	public static final String CONTROL_PC_CLIENT_NOT_AVAILABLE_ERROR_CODE = CONTROL_PC_UNAVAILABLE_ERROR_CODE;
	public static final String MISSION_NOT_EXECUTABLE_ERROR_CODE = "MISSION_NOT_EXECUTABLE";
	public static final String ROBOT_ID_NOT_FOUND_ERROR_CODE = "ROBOT_ID_NOT_FOUND";
	public static final String ROBOT_NOT_READY_ERROR_CODE = "ROBOT_NOT_READY";
	public static final String ROBOT_DISCONNECTED_ERROR_CODE = "ROBOT_DISCONNECTED";
	public static final String ROBOT_RUNTIME_NOT_IDLE_ERROR_CODE = ROBOT_NOT_READY_ERROR_CODE;
	public static final String RETURN_HOME_ALREADY_IN_PROGRESS_ERROR_CODE = "RETURN_HOME_ALREADY_IN_PROGRESS";
	public static final String ROBOT_BUSY_ERROR_CODE = "ROBOT_BUSY";
	public static final int RETURN_HOME_TIMEOUT_SEC = 60;
	public static final int RETURN_HOME_MAX_RETRIES = 0;
	public static final String RETURN_HOME_PLAN_MODE = "execute";

	private final ObjectProvider<ControlPcClient> controlPcClientProvider;
	private final ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;
	private final ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;
	private final ObjectProvider<RobotActionLogRepository> robotActionLogRepositoryProvider;
	private final ObjectProvider<ControlRequestMapStore> controlRequestMapStoreProvider;
	private final MissionService missionService;

	public RobotControlDispatchResult dispatchRobotTask(RobotTaskDispatchCommand command) {
		Mission mission = missionService.getMission(command.missionId());
		log.info(
			"Control PC 작업 전송 요청. missionId={}, robotId={}, requestId={}, sessionId={}, intent={}",
			command.missionId(),
			command.robotId(),
			command.requestId(),
			command.sessionId(),
			command.intent()
		);
		if (isBlank(command.robotId())) {
			missionService.failMission(mission, "로봇 ID가 없습니다.");
			clearMissionFromTabletRuntime(command);
			return RobotControlDispatchResult.failure(
				mission.getMissionId(),
				ROBOT_ID_NOT_FOUND_ERROR_CODE,
				"로봇 ID가 없습니다."
			);
		}
		Optional<RobotControlDispatchResult> blockedResult = validateRobotRuntime(command);
		if (blockedResult.isPresent()) {
			missionService.failMission(mission, blockedResult.get().message());
			clearMissionFromTabletRuntime(command);
			return blockedResult.get();
		}

		if (mission.getMissionStatus().isTerminal()) {
			return RobotControlDispatchResult.failure(
				mission.getMissionId(),
				MISSION_NOT_EXECUTABLE_ERROR_CODE,
				"Terminal Mission은 Control PC로 전달할 수 없습니다: " + mission.getMissionStatus()
			);
		}
		ControlPcClient controlPcClient = controlPcClientProvider.getIfAvailable();
		if (controlPcClient == null) {
			missionService.failMission(mission, "Control PC client bean이 없습니다.");
			clearMissionFromTabletRuntime(command);
			return RobotControlDispatchResult.failure(
				command.missionId(),
				CONTROL_PC_UNAVAILABLE_ERROR_CODE,
				"Control PC client bean이 없습니다."
			);
		}
		Optional<RobotControlDispatchResult> unavailableResult = validateControlPcReady(controlPcClient, command);
		if (unavailableResult.isPresent()) {
			missionService.failMission(mission, unavailableResult.get().message());
			clearMissionFromTabletRuntime(command);
			return unavailableResult.get();
		}
		prepareMissionForControl(mission);
		updateRobotRuntimeForDispatch(command);

		ControlTaskCommand taskCommand = toControlTaskCommand(command);
		log.info(
			"Control PC 전송 명령 생성. missionId={}, robotId={}, controlRequestId={}, taskType={}, timeoutSec={}, maxRetries={}, planOnly={}, planMode={}",
			command.missionId(),
			command.robotId(),
			taskCommand.controlRequestId(),
			taskCommand.controlTaskType(),
			taskCommand.timeoutSec(),
			taskCommand.maxRetries(),
			taskCommand.planOnly(),
			taskCommand.planMode()
		);
		saveControlRequestMap(taskCommand.controlRequestId(), command.missionId(), command.requestId(),
			command.sessionId(), command.tabletId(), command.patientId(), command.bedStationId(), command.robotId());

		ControlSubmitResult result;
		try {
			result = controlPcClient.submitTask(taskCommand);
		} catch (RuntimeException e) {
			missionService.failMission(mission, e.getMessage());
			updateRobotRuntimeAfterDispatchFailure(command, submitExceptionResult(e));
			clearMissionFromTabletRuntime(command);
			return RobotControlDispatchResult.failure(
				mission.getMissionId(),
				CONTROL_PC_CLIENT_EXCEPTION_ERROR_CODE,
				"Control PC task submit 중 예외가 발생했습니다: " + e.getMessage()
			);
		}
		saveRobotActionLog(mission.getMissionId(), command.robotId(), toRobotActionType(command.intent()),
			taskCommand.controlRequestId(), result);
		if (!result.accepted()) {
			log.warn(
				"Control PC 작업 전송 거절. missionId={}, robotId={}, controlRequestId={}, errorCode={}, message={}",
				mission.getMissionId(),
				command.robotId(),
				taskCommand.controlRequestId(),
				result.errorCode(),
				result.message()
			);
			missionService.failMission(mission, result.message());
			updateRobotRuntimeAfterDispatchFailure(command, result);
			clearMissionFromTabletRuntime(command);
			return RobotControlDispatchResult.failure(mission.getMissionId(), result.errorCode(), result.message());
		}
		log.info(
			"Control PC 작업 전송 수락. missionId={}, robotId={}, controlRequestId={}, taskStatus={}",
			mission.getMissionId(),
			command.robotId(),
			taskCommand.controlRequestId(),
			result.taskStatus()
		);
		return RobotControlDispatchResult.success(mission.getMissionId(), result);
	}

	public RobotControlDispatchResult emergencyStop(EmergencyStopDispatchCommand command) {
		ControlPcClient controlPcClient = controlPcClientProvider.getIfAvailable();
		if (controlPcClient == null) {
			return RobotControlDispatchResult.failure(
				null,
				CONTROL_PC_CLIENT_NOT_AVAILABLE_ERROR_CODE,
				"Control PC client bean이 없습니다."
			);
		}
		if (isBlank(command.robotId())) {
			return RobotControlDispatchResult.failure(null, ROBOT_ID_NOT_FOUND_ERROR_CODE, "로봇 ID가 없습니다.");
		}

		Optional<Mission> activeMission = findActiveMission(command);
		if (activeMission.isEmpty()) {
			return RobotControlDispatchResult.failure(
				null,
				ACTIVE_MISSION_NOT_FOUND_ERROR_CODE,
				"긴급정지 대상 active Mission을 찾을 수 없습니다."
			);
		}

		Mission mission = activeMission.get();
		ControlSubmitResult result;
		String controlRequestId = generateControlRequestId();
		try {
			saveControlRequestMap(controlRequestId, mission.getMissionId(), mission.getRequestId(),
				command.sessionId(), command.tabletId(), command.patientId(), command.bedStationId(), command.robotId());
			result = controlPcClient.emergencyStop(new EmergencyStopCommand(
				controlRequestId,
				mission.getMissionId(),
				mission.getRequestId(),
				command.sessionId(),
				command.tabletId(),
				command.patientId(),
				command.bedStationId(),
				command.robotId(),
				command.reason(),
				toTimeoutSec(command.timeoutMs()),
				command.maxRetry()
			));
		} catch (RuntimeException e) {
			return RobotControlDispatchResult.failure(
				mission.getMissionId(),
				CONTROL_PC_CLIENT_EXCEPTION_ERROR_CODE,
				"Control PC emergency stop 중 예외가 발생했습니다: " + e.getMessage()
			);
		}
		saveRobotActionLog(mission.getMissionId(), command.robotId(), RobotActionType.STOP, controlRequestId, result);
		if (!result.accepted()) {
			return RobotControlDispatchResult.failure(mission.getMissionId(), result.errorCode(), result.message());
		}

		missionService.cancelMission(mission, EMERGENCY_STOP_FAIL_REASON);
		updateEmergencyStopRuntime(command, mission);
		return RobotControlDispatchResult.success(mission.getMissionId(), result);
	}

	private Optional<Mission> findActiveMission(EmergencyStopDispatchCommand command) {
		Optional<Mission> robotRuntimeMission = findActiveMissionFromRobotRuntime(command.robotId());
		if (robotRuntimeMission.isPresent()) {
			return robotRuntimeMission;
		}
		Optional<Mission> runtimeMission = findActiveMissionFromTabletRuntime(command.tabletId());
		if (runtimeMission.isPresent()) {
			return runtimeMission;
		}
		if (command.sessionId() == null) {
			return Optional.empty();
		}
		return missionService.findLatestInProgressMission(command.sessionId());
	}

	private Optional<Mission> findActiveMissionFromRobotRuntime(String robotId) {
		if (isBlank(robotId)) {
			return Optional.empty();
		}
		RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return Optional.empty();
		}
		return store.findByRobotId(robotId)
			.map(RobotRuntimeState::currentMissionId)
			.flatMap(missionService::findMission)
			.filter(mission -> mission.getMissionStatus() == MissionStatus.IN_PROGRESS);
	}

	private Optional<Mission> findActiveMissionFromTabletRuntime(String tabletId) {
		if (isBlank(tabletId)) {
			return Optional.empty();
		}
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return Optional.empty();
		}
		return store.findByTabletId(tabletId)
			.map(TabletRuntimeState::missionId)
			.flatMap(missionService::findMission)
			.filter(mission -> mission.getMissionStatus() == MissionStatus.IN_PROGRESS);
	}

	private void prepareMissionForControl(Mission mission) {
		if (mission.getMissionStatus() == MissionStatus.RECEIVED) {
			mission = missionService.changeStatus(mission, MissionStatus.READY);
		}
		if (mission.getMissionStatus() == MissionStatus.READY) {
			missionService.changeStatus(mission, MissionStatus.IN_PROGRESS);
		}
	}

	private ControlSubmitResult submitExceptionResult(RuntimeException exception) {
		return new ControlSubmitResult(
			false,
			null,
			RobotTaskStatus.FAILED.name(),
			exception.getMessage(),
			CONTROL_PC_CLIENT_EXCEPTION_ERROR_CODE
		);
	}

	private Optional<RobotControlDispatchResult> validateRobotRuntime(RobotTaskDispatchCommand command) {
		RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return Optional.of(RobotControlDispatchResult.failure(
				command.missionId(),
				ROBOT_NOT_READY_ERROR_CODE,
				"로봇 런타임 상태 저장소를 사용할 수 없습니다."
			));
		}
		Optional<RobotRuntimeState> current = store.findByRobotId(command.robotId());
		if (current.isEmpty()) {
			return Optional.of(RobotControlDispatchResult.failure(
				command.missionId(),
				ROBOT_NOT_READY_ERROR_CODE,
				"로봇 런타임 상태를 확인할 수 없습니다."
			));
		}
		RobotRuntimeStatus robotStatus = current.get().robotStatus();
		if (robotStatus == RobotRuntimeStatus.OFFLINE) {
			return Optional.of(RobotControlDispatchResult.failure(
				command.missionId(),
				ROBOT_DISCONNECTED_ERROR_CODE,
				"Robot Control PC is disconnected."
			));
		}
		if (command.intent() == Intent.RETURN_HOME) {
			return validateReturnHomeRuntime(command, robotStatus);
		}
		if (RobotAvailabilityPolicy.isRobotAvailableForDelivery(robotStatus)) {
			return Optional.empty();
		}
		return Optional.of(RobotControlDispatchResult.failure(
			command.missionId(),
			ROBOT_NOT_READY_ERROR_CODE,
			"로봇은 다음 미션을 받을 수 없는 상태입니다: " + robotStatus
		));
	}

	private Optional<RobotControlDispatchResult> validateReturnHomeRuntime(
		RobotTaskDispatchCommand command,
		RobotRuntimeStatus robotStatus
	) {
		if (RobotAvailabilityPolicy.isReturnHomeAlreadyInProgress(robotStatus)) {
			return Optional.of(RobotControlDispatchResult.failure(
				command.missionId(),
				RETURN_HOME_ALREADY_IN_PROGRESS_ERROR_CODE,
				"로봇이 이미 원위치 복귀 중입니다."
			));
		}
		if (RobotAvailabilityPolicy.isRobotBusyForReturnHome(robotStatus)) {
			return Optional.of(RobotControlDispatchResult.failure(
				command.missionId(),
				ROBOT_BUSY_ERROR_CODE,
				"로봇이 현재 작업 중입니다: " + robotStatus
			));
		}
		if (robotStatus == RobotRuntimeStatus.OFFLINE) {
			return Optional.of(RobotControlDispatchResult.failure(
				command.missionId(),
				ROBOT_DISCONNECTED_ERROR_CODE,
				"로봇이 오프라인 상태입니다."
			));
		}
		if (RobotAvailabilityPolicy.canExecuteReturnHome(robotStatus)) {
			return Optional.empty();
		}
		return Optional.of(RobotControlDispatchResult.failure(
			command.missionId(),
			ROBOT_NOT_READY_ERROR_CODE,
			"로봇 런타임 상태에서 원위치 복귀를 실행할 수 없습니다: " + robotStatus
		));
	}

	private Optional<RobotControlDispatchResult> validateControlPcReady(
		ControlPcClient controlPcClient,
		RobotTaskDispatchCommand command
	) {
		try {
			ControlHealthResult health = controlPcClient.health(command.robotId());
			if (health.ready()) {
				return Optional.empty();
			}
			return Optional.of(RobotControlDispatchResult.failure(
				command.missionId(),
				ROBOT_DISCONNECTED_ERROR_CODE,
				"Control PC가 준비되지 않았습니다: " + health.message()
			));
		} catch (RuntimeException e) {
			return Optional.of(RobotControlDispatchResult.failure(
				command.missionId(),
				CONTROL_PC_UNAVAILABLE_ERROR_CODE,
				"Control PC health 확인 중 예외가 발생했습니다: " + e.getMessage()
			));
		}
	}

	private ControlTaskCommand toControlTaskCommand(RobotTaskDispatchCommand command) {
		ControlTaskType controlTaskType = toControlTaskType(command.intent());
		String controlRequestId = generateControlRequestId();
		return new ControlTaskCommand(
			controlRequestId,
			command.missionId(),
			command.requestId(),
			command.sessionId(),
			command.tabletId(),
			command.patientId(),
			command.bedStationId(),
			command.robotId(),
			controlTaskType,
			command.targetObject(),
			command.deliveryZone(),
			null,
			null,
			toMaxRetries(command),
			toTimeoutSec(command),
			false,
			toPlanMode(command)
		);
	}

	private Integer toTimeoutSec(RobotTaskDispatchCommand command) {
		if (command.intent() == Intent.RETURN_HOME) {
			return RETURN_HOME_TIMEOUT_SEC;
		}
		return toTimeoutSec(command.timeoutMs());
	}

	private Integer toTimeoutSec(Integer timeoutMs) {
		if (timeoutMs == null) {
			return null;
		}
		return Math.ceilDiv(timeoutMs, 1000);
	}

	private Integer toMaxRetries(RobotTaskDispatchCommand command) {
		if (command.intent() == Intent.RETURN_HOME) {
			return RETURN_HOME_MAX_RETRIES;
		}
		return command.maxRetry();
	}

	private String toPlanMode(RobotTaskDispatchCommand command) {
		if (command.intent() == Intent.RETURN_HOME) {
			return RETURN_HOME_PLAN_MODE;
		}
		return null;
	}

	private String generateControlRequestId() {
		return "ctrl-" + UUID.randomUUID().toString().replace("-", "");
	}

	private ControlTaskType toControlTaskType(Intent intent) {
		if (intent == Intent.DELIVER_OBJECT) {
			return ControlTaskType.PICK_AND_DELIVER;
		}
		if (intent == Intent.RETURN_OBJECT_TO_ORIGIN) {
			return ControlTaskType.RETURN_OBJECT_TO_ORIGIN;
		}
		if (intent == Intent.RETURN_HOME) {
			return ControlTaskType.RETURN_HOME;
		}
		throw new IllegalArgumentException("지원하지 않는 로봇 작업 intent입니다: " + intent);
	}

	private RobotActionType toRobotActionType(Intent intent) {
		if (intent == Intent.DELIVER_OBJECT) {
			return RobotActionType.PICK_AND_PLACE;
		}
		if (intent == Intent.RETURN_OBJECT_TO_ORIGIN) {
			return RobotActionType.PICK_AND_PLACE;
		}
		if (intent == Intent.RETURN_HOME) {
			return RobotActionType.HOME;
		}
		throw new IllegalArgumentException("지원하지 않는 로봇 작업 intent입니다: " + intent);
	}

	private void updateEmergencyStopRuntime(EmergencyStopDispatchCommand command, Mission mission) {
		safeRuntimeUpdate("emergency-stop runtime update", () -> {
			OffsetDateTime now = OffsetDateTime.now();
			updateMissionRuntime(command, mission, now);
			updateTabletRuntime(command, mission, now);
			updateRobotRuntimeForEmergencyStop(command, mission, now);
		});
	}

	private void updateMissionRuntime(EmergencyStopDispatchCommand command, Mission mission, OffsetDateTime updatedAt) {
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		MissionRuntimeState current = store.findByMissionId(mission.getMissionId()).orElse(null);
		store.update(new UpdateMissionRuntimeStateCommand(
			mission.getMissionId(),
			mission.getRequestId(),
			mission.getSessionId(),
			valueOrDefault(current == null ? null : current.patientId(), command.patientId()),
			valueOrDefault(current == null ? null : current.tabletId(), command.tabletId()),
			valueOrDefault(current == null ? null : current.bedStationId(), command.bedStationId()),
			valueOrDefault(current == null ? null : current.robotId(), command.robotId()),
			mission.getIntent(),
			MissionStatus.CANCELED,
			current == null ? null : current.requestedTarget(),
			current == null ? null : current.currentStep(),
			current == null ? null : current.progressPercent(),
			current == null ? null : current.etaSeconds(),
			current == null ? null : current.stepList(),
			RobotTaskStatus.SAFETY_STOP,
			"긴급정지 요청으로 미션을 중단했습니다.",
			EMERGENCY_STOP_ERROR_CODE,
			current == null ? 0 : current.retryCount(),
			EMERGENCY_STOP_FAIL_REASON,
			updatedAt
		));
	}

	private void updateRobotRuntimeForDispatch(RobotTaskDispatchCommand command) {
		safeRuntimeUpdate("robot runtime dispatch update", () -> {
			RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
			if (store == null) {
				return;
			}
			store.update(new UpdateRobotRuntimeStateCommand(
				command.robotId(),
				toRobotRuntimeStatus(command.intent()),
				command.missionId(),
				RobotTaskStatus.RECEIVED,
				null,
				OffsetDateTime.now()
			));
		});
	}

	private RobotRuntimeStatus toRobotRuntimeStatus(Intent intent) {
		if (intent == Intent.RETURN_HOME) {
			return RobotRuntimeStatus.RETURNING_HOME;
		}
		return RobotRuntimeStatus.EXECUTING;
	}

	private void updateRobotRuntimeAfterDispatchFailure(RobotTaskDispatchCommand command, ControlSubmitResult result) {
		safeRuntimeUpdate("robot runtime dispatch failure update", () -> {
			RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
			if (store == null) {
				return;
			}
			store.update(new UpdateRobotRuntimeStateCommand(
				command.robotId(),
				RobotRuntimeStatus.ERROR,
				command.missionId(),
				toTaskStatus(result.taskStatus()),
				result.errorCode(),
				OffsetDateTime.now()
			));
		});
	}

	private void updateRobotRuntimeForEmergencyStop(
		EmergencyStopDispatchCommand command,
		Mission mission,
		OffsetDateTime updatedAt
	) {
		RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		store.update(new UpdateRobotRuntimeStateCommand(
			command.robotId(),
			RobotRuntimeStatus.STOPPED,
			mission.getMissionId(),
			RobotTaskStatus.SAFETY_STOP,
			EMERGENCY_STOP_ERROR_CODE,
			updatedAt
		));
	}

	private void clearMissionFromTabletRuntime(RobotTaskDispatchCommand command) {
		safeRuntimeUpdate("dispatch fail tablet runtime update", () -> {
			TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
			if (store == null || isBlank(command.tabletId())) {
				return;
			}
			TabletRuntimeState current = store.findByTabletId(command.tabletId()).orElse(null);
			if (current != null && current.missionId() != null
				&& !current.missionId().equals(command.missionId())) {
				return;
			}
			OffsetDateTime updatedAt = OffsetDateTime.now();
			store.update(new UpdateTabletRuntimeStateCommand(
				command.tabletId(),
				valueOrDefault(current == null ? null : current.patientId(), command.patientId()),
				valueOrDefault(current == null ? null : current.bedStationId(), command.bedStationId()),
				current == null ? null : current.robotId(),
				valueOrDefault(current == null ? null : current.sessionId(), command.sessionId()),
				null,
				current == null ? null : current.nurseCallId(),
				current == null || current.hasActiveSession(),
				false,
				current != null && current.hasActiveNurseCall(),
				updatedAt
			));
		});
	}

	private void updateTabletRuntime(EmergencyStopDispatchCommand command, Mission mission, OffsetDateTime updatedAt) {
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null || isBlank(command.tabletId())) {
			return;
		}
		TabletRuntimeState current = store.findByTabletId(command.tabletId()).orElse(null);
		store.update(new UpdateTabletRuntimeStateCommand(
			command.tabletId(),
			valueOrDefault(current == null ? null : current.patientId(), command.patientId()),
			valueOrDefault(current == null ? null : current.bedStationId(), command.bedStationId()),
			null,
			valueOrDefault(current == null ? null : current.sessionId(), command.sessionId()),
			null,
			current == null ? null : current.nurseCallId(),
			current != null && current.hasActiveSession(),
			false,
			current != null && current.hasActiveNurseCall(),
			updatedAt
		));
	}

	private void saveControlRequestMap(
		String controlRequestId,
		Long missionId,
		Long requestId,
		Long sessionId,
		String tabletId,
		Long patientId,
		Long bedStationId,
		String robotId
	) {
		safeRuntimeUpdate("control-request-map save", () -> {
			ControlRequestMapStore store = controlRequestMapStoreProvider.getIfAvailable();
			if (store == null) {
				log.debug(
					"Control request 매핑 저장 생략. reason=store_unavailable, controlRequestId={}, missionId={}, robotId={}",
					controlRequestId,
					missionId,
					robotId
				);
				return;
			}
			store.save(new ControlRequestMapEntry(
				controlRequestId,
				missionId,
				requestId,
				sessionId,
				tabletId,
				patientId,
				bedStationId,
				robotId,
				OffsetDateTime.now()
			));
		});
	}

	private void saveRobotActionLog(
		Long missionId,
		String robotId,
		RobotActionType actionType,
		String controlRequestId,
		ControlSubmitResult result
	) {
		try {
			RobotActionLogRepository robotActionLogRepository = robotActionLogRepositoryProvider.getIfAvailable();
			if (robotActionLogRepository == null) {
				return;
			}
			RobotActionLog actionLog = RobotActionLog.create(missionId, robotId, actionType);
			actionLog.assignControlRequestId(controlRequestId);
			actionLog.recordResult(
				toActionResult(result),
				toTaskStatus(result.taskStatus()),
				result.message(),
				null,
				null
			);
			RobotErrorCode errorCode = toErrorCode(result.errorCode());
			if (errorCode != null) {
				actionLog.recordError(errorCode, result.message());
			}
			robotActionLogRepository.save(actionLog);
		} catch (RuntimeException e) {
			log.warn("RobotActionLog 저장에 실패했습니다. missionId={}, robotId={}, actionType={}",
				missionId,
				robotId,
				actionType,
				e
			);
		}
	}

	private void safeRuntimeUpdate(String operation, Runnable update) {
		try {
			update.run();
		} catch (RuntimeException e) {
			log.warn("Redis runtime update 실패를 무시합니다. operation={}", operation, e);
		}
	}

	private RobotActionResult toActionResult(ControlSubmitResult result) {
		if (result.accepted()) {
			return RobotActionResult.SUCCESS;
		}
		return RobotActionResult.FAIL;
	}

	private RobotTaskStatus toTaskStatus(String taskStatus) {
		if (isBlank(taskStatus)) {
			return RobotTaskStatus.UNKNOWN;
		}
		return RobotTaskStatus.from(taskStatus);
	}

	private RobotErrorCode toErrorCode(String errorCode) {
		if (isBlank(errorCode)) {
			return null;
		}
		try {
			return RobotErrorCode.valueOf(errorCode);
		} catch (IllegalArgumentException e) {
			return null;
		}
	}

	private <T> T valueOrDefault(T currentValue, T defaultValue) {
		return currentValue == null ? defaultValue : currentValue;
	}

	private boolean isBlank(String value) {
		return value == null || value.isBlank();
	}
}
