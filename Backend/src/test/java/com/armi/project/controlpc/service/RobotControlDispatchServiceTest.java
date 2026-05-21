package com.armi.project.controlpc.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;

import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.controlpc.client.ControlPcClient;
import com.armi.project.controlpc.dto.ControlHealthResult;
import com.armi.project.controlpc.dto.ControlSubmitResult;
import com.armi.project.controlpc.dto.ControlTaskCommand;
import com.armi.project.controlpc.dto.ControlTaskType;
import com.armi.project.controlpc.dto.EmergencyStopCommand;
import com.armi.project.controlpc.dto.EmergencyStopDispatchCommand;
import com.armi.project.controlpc.dto.RobotControlDispatchResult;
import com.armi.project.controlpc.dto.RobotTaskDispatchCommand;
import com.armi.project.controlpc.store.ControlRequestMapStore;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.robotactionlog.entity.RobotActionLog;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;
import com.armi.project.domain.robotactionlog.repository.RobotActionLogRepository;

@ExtendWith(MockitoExtension.class)
class RobotControlDispatchServiceTest {

	@Mock
	private ObjectProvider<ControlPcClient> controlPcClientProvider;

	@Mock
	private ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<RobotActionLogRepository> robotActionLogRepositoryProvider;

	@Mock
	private ObjectProvider<ControlRequestMapStore> controlRequestMapStoreProvider;

	@Mock
	private ControlPcClient controlPcClient;

	@Mock
	private MissionService missionService;

	@Mock
	private RobotActionLogRepository robotActionLogRepository;

	@Mock
	private MissionRuntimeStateStore missionRuntimeStateStore;

	@Mock
	private RobotRuntimeStateStore robotRuntimeStateStore;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

	@Test
	@DisplayName("DELIVER_OBJECT dispatch moves mission to IN_PROGRESS and submits Control PC task")
	void dispatchRobotTask_deliverObject_success() {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, MissionStatus.RECEIVED);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		stubControlPcReady();
		stubRobotRuntime(RobotRuntimeStatus.IDLE);
		when(robotActionLogRepositoryProvider.getIfAvailable()).thenReturn(robotActionLogRepository);
		when(missionService.getMission(5008L)).thenReturn(mission);
		when(missionService.changeStatus(eq(mission), any(MissionStatus.class))).thenAnswer(invocation -> {
			MissionStatus status = invocation.getArgument(1);
			mission.changeStatus(status);
			return mission;
		});
		when(controlPcClient.submitTask(any(ControlTaskCommand.class))).thenReturn(success("COMPLETED", null));

		RobotControlDispatchResult result = service.dispatchRobotTask(new RobotTaskDispatchCommand(
			5008L,
			"ROBOT-01",
			7001L,
			3001L,
			101L,
			"TAB-05",
			12L,
			Intent.DELIVER_OBJECT,
			"water",
			"PATIENT_REACHABLE_AREA",
			3500,
			2
		));

		ArgumentCaptor<ControlTaskCommand> commandCaptor = ArgumentCaptor.forClass(ControlTaskCommand.class);
		assertThat(result.success()).isTrue();
		assertThat(mission.getMissionStatus()).isEqualTo(MissionStatus.IN_PROGRESS);
		verify(controlPcClient).submitTask(commandCaptor.capture());
		assertThat(commandCaptor.getValue().controlTaskType()).isEqualTo(ControlTaskType.PICK_AND_DELIVER);
		assertThat(commandCaptor.getValue().timeoutSec()).isEqualTo(4);
		assertThat(commandCaptor.getValue().maxRetries()).isEqualTo(2);
		verify(robotActionLogRepository).save(any(RobotActionLog.class));
	}

	@Test
	@DisplayName("RETURN_OBJECT_TO_ORIGIN dispatch sends Control PC return-object task without delivery fields")
	void dispatchRobotTask_returnObjectToOrigin_success() {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5011L, MissionStatus.RECEIVED);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		stubControlPcReady();
		stubRobotRuntime(RobotRuntimeStatus.IDLE);
		when(robotActionLogRepositoryProvider.getIfAvailable()).thenReturn(robotActionLogRepository);
		when(missionService.getMission(5011L)).thenReturn(mission);
		when(missionService.changeStatus(eq(mission), any(MissionStatus.class))).thenAnswer(invocation -> {
			MissionStatus status = invocation.getArgument(1);
			mission.changeStatus(status);
			return mission;
		});
		when(controlPcClient.submitTask(any(ControlTaskCommand.class))).thenReturn(success("RECEIVED", null));

		RobotControlDispatchResult result = service.dispatchRobotTask(new RobotTaskDispatchCommand(
			5011L,
			"ROBOT-01",
			7001L,
			3001L,
			101L,
			"TAB-05",
			12L,
			Intent.RETURN_OBJECT_TO_ORIGIN,
			"cell_phone",
			null,
			120_000,
			0
		));

		ArgumentCaptor<ControlTaskCommand> commandCaptor = ArgumentCaptor.forClass(ControlTaskCommand.class);
		assertThat(result.success()).isTrue();
		verify(controlPcClient).submitTask(commandCaptor.capture());
		assertThat(commandCaptor.getValue().controlTaskType()).isEqualTo(ControlTaskType.RETURN_OBJECT_TO_ORIGIN);
		assertThat(commandCaptor.getValue().robotId()).isEqualTo("ROBOT-01");
		assertThat(commandCaptor.getValue().targetItem()).isEqualTo("cell_phone");
		assertThat(commandCaptor.getValue().deliveryZone()).isNull();
		assertThat(commandCaptor.getValue().timeoutSec()).isEqualTo(120);
		assertThat(commandCaptor.getValue().maxRetries()).isZero();
		assertThat(commandCaptor.getValue().planOnly()).isFalse();
		assertThat(commandCaptor.getValue().planMode()).isNull();
	}

	@Test
	@DisplayName("EMERGENCY_STOP cancels active mission and sends EmergencyStopCommand")
	void emergencyStop_cancelsActiveMission_success() {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, MissionStatus.IN_PROGRESS);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotActionLogRepositoryProvider.getIfAvailable()).thenReturn(robotActionLogRepository);
		when(missionService.findLatestInProgressMission(3001L)).thenReturn(Optional.of(mission));
		when(controlPcClient.emergencyStop(any(EmergencyStopCommand.class))).thenReturn(success(
			RobotControlDispatchService.SAFETY_STOP_TASK_STATUS,
			RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE
		));
		when(missionService.cancelMission(mission, RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON))
			.thenAnswer(invocation -> {
				mission.cancel(RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON);
				return mission;
			});

		RobotControlDispatchResult result = service.emergencyStop(new EmergencyStopDispatchCommand(
			"TAB-05",
			"ROBOT-01",
			null,
			3001L,
			101L,
			12L,
			"stop",
			null,
			null
		));

		ArgumentCaptor<EmergencyStopCommand> commandCaptor = ArgumentCaptor.forClass(EmergencyStopCommand.class);
		assertThat(result.success()).isTrue();
		assertThat(result.missionId()).isEqualTo(5008L);
		assertThat(mission.getMissionStatus()).isEqualTo(MissionStatus.CANCELED);
		assertThat(mission.getFailReason()).isEqualTo(RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON);
		verify(controlPcClient).emergencyStop(commandCaptor.capture());
		assertThat(commandCaptor.getValue().missionId()).isEqualTo(5008L);
		verify(robotActionLogRepository).save(any(RobotActionLog.class));
		ArgumentCaptor<UpdateRobotRuntimeStateCommand> runtimeCaptor =
			ArgumentCaptor.forClass(UpdateRobotRuntimeStateCommand.class);
		verify(robotRuntimeStateStore).update(runtimeCaptor.capture());
		assertThat(runtimeCaptor.getValue().robotStatus()).isEqualTo(RobotRuntimeStatus.STOPPED);
		assertThat(runtimeCaptor.getValue().currentMissionId()).isEqualTo(5008L);
		assertThat(runtimeCaptor.getValue().lastTaskStatus()).isEqualTo(RobotTaskStatus.SAFETY_STOP);
		assertThat(runtimeCaptor.getValue().lastErrorCode())
			.isEqualTo(RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE);
	}

	@ParameterizedTest
	@EnumSource(
		value = RobotRuntimeStatus.class,
		names = {"EXECUTING", "RETURNING_HOME", "STOPPED", "ERROR", "OFFLINE", "UNKNOWN"}
	)
	@DisplayName("DELIVER_OBJECT dispatch is blocked when robot runtime is not ready")
	void dispatchRobotTask_nonIdleRobot_blocksGeneralRobotTask(RobotRuntimeStatus robotRuntimeStatus) {
		RobotControlDispatchService service = createService();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.of(new RobotRuntimeState(
			"ROBOT-01",
			robotRuntimeStatus,
			5008L,
			RobotTaskStatus.SAFETY_STOP,
			RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE,
			null
		)));

		RobotControlDispatchResult result = service.dispatchRobotTask(new RobotTaskDispatchCommand(
			5009L,
			"ROBOT-01",
			7001L,
			3001L,
			101L,
			"TAB-05",
			12L,
			Intent.DELIVER_OBJECT,
			"water",
			"PATIENT_REACHABLE_AREA",
			null,
			null
		));

		assertThat(result.success()).isFalse();
		if (robotRuntimeStatus == RobotRuntimeStatus.OFFLINE) {
			assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.ROBOT_DISCONNECTED_ERROR_CODE);
		} else {
			assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.ROBOT_NOT_READY_ERROR_CODE);
		}
		verify(controlPcClient, never()).submitTask(any(ControlTaskCommand.class));
	}

	@Test
	@DisplayName("DELIVER_OBJECT dispatch is blocked when robot runtime state is missing")
	void dispatchRobotTask_missingRobotRuntime_blocksDelivery() {
		RobotControlDispatchService service = createService();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());

		RobotControlDispatchResult result = service.dispatchRobotTask(deliverCommand(5009L));

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.ROBOT_NOT_READY_ERROR_CODE);
		verify(controlPcClient, never()).submitTask(any(ControlTaskCommand.class));
	}

	@ParameterizedTest
	@EnumSource(value = RobotRuntimeStatus.class, names = {"IDLE"})
	@DisplayName("DELIVER_OBJECT dispatch is allowed only when robot runtime is IDLE")
	void dispatchRobotTask_deliveryReadyRobot_allowsDelivery(RobotRuntimeStatus robotRuntimeStatus) {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, MissionStatus.READY);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		stubControlPcReady();
		stubRobotRuntime(robotRuntimeStatus);
		when(missionService.getMission(5008L)).thenReturn(mission);
		when(missionService.changeStatus(eq(mission), eq(MissionStatus.IN_PROGRESS))).thenAnswer(invocation -> {
			mission.changeStatus(MissionStatus.IN_PROGRESS);
			return mission;
		});
		when(controlPcClient.submitTask(any(ControlTaskCommand.class))).thenReturn(success("RECEIVED", null));

		RobotControlDispatchResult result = service.dispatchRobotTask(deliverCommand(5008L));

		assertThat(result.success()).isTrue();
		verify(controlPcClient).submitTask(any(ControlTaskCommand.class));
	}

	@ParameterizedTest
	@EnumSource(
		value = RobotRuntimeStatus.class,
		names = {"IDLE", "STOPPED", "ERROR", "UNKNOWN"}
	)
	@DisplayName("RETURN_HOME dispatch is allowed for recovery-capable robot runtime states")
	void dispatchRobotTask_returnHomeAllowedForRecoveryStates(RobotRuntimeStatus robotRuntimeStatus) {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5010L, MissionStatus.RECEIVED);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		stubControlPcReady();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.of(new RobotRuntimeState(
			"ROBOT-01",
			robotRuntimeStatus,
			5008L,
			RobotTaskStatus.SAFETY_STOP,
			RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE,
			null
		)));
		when(robotActionLogRepositoryProvider.getIfAvailable()).thenReturn(robotActionLogRepository);
		when(missionService.getMission(5010L)).thenReturn(mission);
		when(missionService.changeStatus(eq(mission), any(MissionStatus.class))).thenAnswer(invocation -> {
			MissionStatus status = invocation.getArgument(1);
			mission.changeStatus(status);
			return mission;
		});
		when(controlPcClient.submitTask(any(ControlTaskCommand.class))).thenReturn(success("RECEIVED", null));

		RobotControlDispatchResult result = service.dispatchRobotTask(new RobotTaskDispatchCommand(
			5010L,
			"ROBOT-01",
			7001L,
			3001L,
			101L,
			"TAB-05",
			12L,
			Intent.RETURN_HOME,
			null,
			null,
			null,
			null
		));

		ArgumentCaptor<UpdateRobotRuntimeStateCommand> commandCaptor =
			ArgumentCaptor.forClass(UpdateRobotRuntimeStateCommand.class);
		ArgumentCaptor<ControlTaskCommand> taskCommandCaptor = ArgumentCaptor.forClass(ControlTaskCommand.class);
		assertThat(result.success()).isTrue();
		verify(controlPcClient).submitTask(taskCommandCaptor.capture());
		assertThat(taskCommandCaptor.getValue().controlTaskType()).isEqualTo(ControlTaskType.RETURN_HOME);
		assertThat(taskCommandCaptor.getValue().targetItem()).isNull();
		assertThat(taskCommandCaptor.getValue().deliveryZone()).isNull();
		assertThat(taskCommandCaptor.getValue().timeoutSec()).isEqualTo(RobotControlDispatchService.RETURN_HOME_TIMEOUT_SEC);
		assertThat(taskCommandCaptor.getValue().maxRetries()).isEqualTo(RobotControlDispatchService.RETURN_HOME_MAX_RETRIES);
		assertThat(taskCommandCaptor.getValue().planOnly()).isFalse();
		assertThat(taskCommandCaptor.getValue().planMode()).isEqualTo(RobotControlDispatchService.RETURN_HOME_PLAN_MODE);
		verify(robotRuntimeStateStore).update(commandCaptor.capture());
		assertThat(commandCaptor.getValue().robotStatus()).isEqualTo(RobotRuntimeStatus.RETURNING_HOME);
	}

	@ParameterizedTest
	@EnumSource(value = RobotRuntimeStatus.class, names = {"RETURNING_HOME", "EXECUTING", "OFFLINE"})
	@DisplayName("RETURN_HOME dispatch is blocked for duplicate, busy, or offline robot states")
	void dispatchRobotTask_returnHomeBlockedForUnavailableStates(RobotRuntimeStatus robotRuntimeStatus) {
		RobotControlDispatchService service = createService();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.of(new RobotRuntimeState(
			"ROBOT-01",
			robotRuntimeStatus,
			5008L,
			RobotTaskStatus.EXECUTING,
			null,
			null
		)));

		RobotControlDispatchResult result = service.dispatchRobotTask(new RobotTaskDispatchCommand(
			5010L,
			"ROBOT-01",
			7001L,
			3001L,
			101L,
			"TAB-05",
			12L,
			Intent.RETURN_HOME,
			null,
			null,
			null,
			null
		));

		assertThat(result.success()).isFalse();
		if (robotRuntimeStatus == RobotRuntimeStatus.RETURNING_HOME) {
			assertThat(result.errorCode())
				.isEqualTo(RobotControlDispatchService.RETURN_HOME_ALREADY_IN_PROGRESS_ERROR_CODE);
		} else if (robotRuntimeStatus == RobotRuntimeStatus.OFFLINE) {
			assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.ROBOT_DISCONNECTED_ERROR_CODE);
		} else {
			assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.ROBOT_BUSY_ERROR_CODE);
		}
		verify(controlPcClient, never()).submitTask(any(ControlTaskCommand.class));
	}

	@ParameterizedTest
	@EnumSource(value = MissionStatus.class, names = {"COMPLETED", "FAILED", "CANCELED"})
	@DisplayName("terminal Mission dispatch is blocked before Control PC submit")
	void dispatchRobotTask_terminalMission_blocksControlPcSubmit(MissionStatus terminalStatus) {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, terminalStatus);
		stubRobotRuntime(RobotRuntimeStatus.IDLE);
		when(missionService.getMission(5008L)).thenReturn(mission);

		RobotControlDispatchResult result = service.dispatchRobotTask(deliverCommand(5008L));

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.MISSION_NOT_EXECUTABLE_ERROR_CODE);
		verify(controlPcClient, never()).submitTask(any(ControlTaskCommand.class));
	}

	@Test
	@DisplayName("ControlPcClient absence returns failure result")
	void dispatchRobotTask_missingControlPcClient_returnsFailure() {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, MissionStatus.READY);
		stubRobotRuntime(RobotRuntimeStatus.IDLE);
		when(missionService.getMission(5008L)).thenReturn(mission);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(null);
		when(missionService.failMission(eq(mission), any(String.class))).thenReturn(mission);

		RobotControlDispatchResult result = service.dispatchRobotTask(deliverCommand(5008L));

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.CONTROL_PC_CLIENT_NOT_AVAILABLE_ERROR_CODE);
	}

	@Test
	@DisplayName("Control PC health failure blocks robot dispatch")
	void dispatchRobotTask_controlPcHealthFailure_returnsUnavailable() {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, MissionStatus.READY);
		stubRobotRuntime(RobotRuntimeStatus.IDLE);
		when(missionService.getMission(5008L)).thenReturn(mission);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		when(controlPcClient.health(org.mockito.ArgumentMatchers.anyString())).thenReturn(new ControlHealthResult(false, "not ready"));
		when(missionService.failMission(eq(mission), any(String.class))).thenReturn(mission);

		RobotControlDispatchResult result = service.dispatchRobotTask(deliverCommand(5008L));

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.ROBOT_DISCONNECTED_ERROR_CODE);
		verify(controlPcClient, never()).submitTask(any(ControlTaskCommand.class));
	}

	@ParameterizedTest
	@EnumSource(value = RobotRuntimeStatus.class, names = {"ERROR", "UNKNOWN"})
	@DisplayName("RETURN_HOME is blocked when health check fails even for recovery-capable states")
	void dispatchRobotTask_returnHomeHealthFailure_blocksRecoveryStates(RobotRuntimeStatus robotRuntimeStatus) {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5010L, MissionStatus.READY);
		stubRobotRuntime(robotRuntimeStatus);
		when(missionService.getMission(5010L)).thenReturn(mission);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		when(controlPcClient.health(org.mockito.ArgumentMatchers.anyString())).thenReturn(new ControlHealthResult(false, "not ready"));
		when(missionService.failMission(eq(mission), any(String.class))).thenReturn(mission);

		RobotControlDispatchResult result = service.dispatchRobotTask(new RobotTaskDispatchCommand(
			5010L,
			"ROBOT-01",
			7001L,
			3001L,
			101L,
			"TAB-05",
			12L,
			Intent.RETURN_HOME,
			null,
			null,
			null,
			null
		));

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.ROBOT_DISCONNECTED_ERROR_CODE);
		verify(controlPcClient, never()).submitTask(any(ControlTaskCommand.class));
	}

	@Test
	@DisplayName("submitTask failure response fails mission and returns failure")
	void dispatchRobotTask_submitFailure_failsMission() {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, MissionStatus.READY);
		ControlSubmitResult failure = failure("TARGET_NOT_FOUND", "target missing");
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		stubControlPcReady();
		stubRobotRuntime(RobotRuntimeStatus.IDLE);
		when(robotActionLogRepositoryProvider.getIfAvailable()).thenReturn(robotActionLogRepository);
		when(missionService.getMission(5008L)).thenReturn(mission);
		when(missionService.changeStatus(eq(mission), eq(MissionStatus.IN_PROGRESS))).thenAnswer(invocation -> {
			mission.changeStatus(MissionStatus.IN_PROGRESS);
			return mission;
		});
		when(controlPcClient.submitTask(any(ControlTaskCommand.class))).thenReturn(failure);
		when(missionService.failMission(mission, "target missing")).thenAnswer(invocation -> {
			mission.fail("target missing");
			return mission;
		});

		RobotControlDispatchResult result = service.dispatchRobotTask(deliverCommand(5008L));

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo("TARGET_NOT_FOUND");
		assertThat(mission.getMissionStatus()).isEqualTo(MissionStatus.FAILED);
	}

	@Test
	@DisplayName("submitTask exception fails mission and returns failure without propagating")
	void dispatchRobotTask_submitException_returnsFailure() {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, MissionStatus.READY);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		stubControlPcReady();
		stubRobotRuntime(RobotRuntimeStatus.IDLE);
		when(missionService.getMission(5008L)).thenReturn(mission);
		when(missionService.changeStatus(eq(mission), eq(MissionStatus.IN_PROGRESS))).thenAnswer(invocation -> {
			mission.changeStatus(MissionStatus.IN_PROGRESS);
			return mission;
		});
		when(controlPcClient.submitTask(any(ControlTaskCommand.class))).thenThrow(new IllegalStateException("boom"));
		when(missionService.failMission(mission, "boom")).thenAnswer(invocation -> {
			mission.fail("boom");
			return mission;
		});

		RobotControlDispatchResult result = service.dispatchRobotTask(deliverCommand(5008L));

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.CONTROL_PC_CLIENT_EXCEPTION_ERROR_CODE);
		assertThat(mission.getMissionStatus()).isEqualTo(MissionStatus.FAILED);
	}

	@Test
	@DisplayName("Redis runtime update failure does not break successful task dispatch")
	void dispatchRobotTask_runtimeUpdateFailure_doesNotBreakDispatchResult() {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, MissionStatus.RECEIVED);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		stubControlPcReady();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.of(new RobotRuntimeState(
			"ROBOT-01",
			RobotRuntimeStatus.IDLE,
			null,
			null,
			null,
			null
		)));
		doThrow(new IllegalStateException("redis down"))
			.when(robotRuntimeStateStore).update(any(UpdateRobotRuntimeStateCommand.class));
		when(missionService.getMission(5008L)).thenReturn(mission);
		when(missionService.changeStatus(eq(mission), any(MissionStatus.class))).thenAnswer(invocation -> {
			MissionStatus status = invocation.getArgument(1);
			mission.changeStatus(status);
			return mission;
		});
		when(controlPcClient.submitTask(any(ControlTaskCommand.class))).thenReturn(success("RECEIVED", null));

		RobotControlDispatchResult result = service.dispatchRobotTask(deliverCommand(5008L));

		assertThat(result.success()).isTrue();
		assertThat(result.missionId()).isEqualTo(5008L);
		verify(controlPcClient).submitTask(any(ControlTaskCommand.class));
	}

	@Test
	@DisplayName("RobotActionLog save failure does not break successful task dispatch")
	void dispatchRobotTask_actionLogFailure_doesNotBreakDispatchResult() {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, MissionStatus.READY);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		stubControlPcReady();
		stubRobotRuntime(RobotRuntimeStatus.IDLE);
		when(robotActionLogRepositoryProvider.getIfAvailable()).thenReturn(robotActionLogRepository);
		doThrow(new IllegalStateException("db down"))
			.when(robotActionLogRepository).save(any(RobotActionLog.class));
		when(missionService.getMission(5008L)).thenReturn(mission);
		when(missionService.changeStatus(eq(mission), eq(MissionStatus.IN_PROGRESS))).thenAnswer(invocation -> {
			mission.changeStatus(MissionStatus.IN_PROGRESS);
			return mission;
		});
		when(controlPcClient.submitTask(any(ControlTaskCommand.class))).thenReturn(success("RECEIVED", null));

		RobotControlDispatchResult result = service.dispatchRobotTask(deliverCommand(5008L));

		assertThat(result.success()).isTrue();
		assertThat(result.missionId()).isEqualTo(5008L);
		verify(robotActionLogRepository).save(any(RobotActionLog.class));
	}

	@Test
	@DisplayName("emergencyStop exception does not cancel active mission")
	void emergencyStop_exception_doesNotCancelActiveMission() {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, MissionStatus.IN_PROGRESS);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		when(missionService.findLatestInProgressMission(3001L)).thenReturn(Optional.of(mission));
		when(controlPcClient.emergencyStop(any(EmergencyStopCommand.class))).thenThrow(new IllegalStateException("boom"));

		RobotControlDispatchResult result = service.emergencyStop(emergencyCommand());

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.CONTROL_PC_CLIENT_EXCEPTION_ERROR_CODE);
		assertThat(mission.getMissionStatus()).isEqualTo(MissionStatus.IN_PROGRESS);
		verify(missionService, never()).cancelMission(any(Mission.class), any(String.class));
	}

	@Test
	@DisplayName("Redis runtime update failure does not break successful emergency stop")
	void emergencyStop_runtimeUpdateFailure_doesNotBreakDispatchResult() {
		RobotControlDispatchService service = createService();
		Mission mission = createMission(5008L, MissionStatus.IN_PROGRESS);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		when(missionService.findLatestInProgressMission(3001L)).thenReturn(Optional.of(mission));
		when(controlPcClient.emergencyStop(any(EmergencyStopCommand.class))).thenReturn(success(
			RobotControlDispatchService.SAFETY_STOP_TASK_STATUS,
			RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE
		));
		when(missionService.cancelMission(mission, RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON))
			.thenAnswer(invocation -> {
				mission.cancel(RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON);
				return mission;
			});
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5008L)).thenReturn(Optional.empty());
		doThrow(new IllegalStateException("redis down"))
			.when(missionRuntimeStateStore).update(any());

		RobotControlDispatchResult result = service.emergencyStop(emergencyCommand());

		assertThat(result.success()).isTrue();
		assertThat(result.missionId()).isEqualTo(5008L);
		assertThat(mission.getMissionStatus()).isEqualTo(MissionStatus.CANCELED);
	}

	@Test
	@DisplayName("active mission lookup prefers robot runtime over tablet runtime and DB")
	void emergencyStop_prefersRobotRuntimeMission() {
		RobotControlDispatchService service = createService();
		Mission robotMission = createMission(6001L, MissionStatus.IN_PROGRESS);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.of(new RobotRuntimeState(
			"ROBOT-01",
			RobotRuntimeStatus.EXECUTING,
			6001L,
			RobotTaskStatus.EXECUTING,
			null,
			null
		)));
		when(missionService.findMission(6001L)).thenReturn(Optional.of(robotMission));
		when(controlPcClient.emergencyStop(any(EmergencyStopCommand.class))).thenReturn(success(
			RobotControlDispatchService.SAFETY_STOP_TASK_STATUS,
			RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE
		));
		when(missionService.cancelMission(robotMission, RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON))
			.thenAnswer(invocation -> {
				robotMission.cancel(RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON);
				return robotMission;
			});

		RobotControlDispatchResult result = service.emergencyStop(emergencyCommand());

		assertThat(result.success()).isTrue();
		assertThat(result.missionId()).isEqualTo(6001L);
		verify(tabletRuntimeStateStore, never()).findByTabletId(any(String.class));
		verify(missionService, never()).findLatestInProgressMission(any(Long.class));
	}

	@Test
	@DisplayName("active mission lookup falls back to tablet runtime before DB")
	void emergencyStop_usesTabletRuntimeWhenRobotRuntimeMissing() {
		RobotControlDispatchService service = createService();
		Mission tabletMission = createMission(6002L, MissionStatus.IN_PROGRESS);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.of(new TabletRuntimeState(
			"TAB-05",
			101L,
			12L,
			"ROBOT-01",
			3001L,
			6002L,
			null,
			true,
			true,
			false,
			null
		)));
		when(missionService.findMission(6002L)).thenReturn(Optional.of(tabletMission));
		when(controlPcClient.emergencyStop(any(EmergencyStopCommand.class))).thenReturn(success(
			RobotControlDispatchService.SAFETY_STOP_TASK_STATUS,
			RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE
		));
		when(missionService.cancelMission(tabletMission, RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON))
			.thenAnswer(invocation -> {
				tabletMission.cancel(RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON);
				return tabletMission;
			});

		RobotControlDispatchResult result = service.emergencyStop(emergencyCommand());

		assertThat(result.success()).isTrue();
		assertThat(result.missionId()).isEqualTo(6002L);
		verify(missionService, never()).findLatestInProgressMission(any(Long.class));
	}

	@Test
	@DisplayName("active mission lookup falls back to DB when Redis has no mission")
	void emergencyStop_usesDbWhenRuntimeMissing() {
		RobotControlDispatchService service = createService();
		Mission dbMission = createMission(6003L, MissionStatus.IN_PROGRESS);
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.empty());
		when(missionService.findLatestInProgressMission(3001L)).thenReturn(Optional.of(dbMission));
		when(controlPcClient.emergencyStop(any(EmergencyStopCommand.class))).thenReturn(success(
			RobotControlDispatchService.SAFETY_STOP_TASK_STATUS,
			RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE
		));
		when(missionService.cancelMission(dbMission, RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON))
			.thenAnswer(invocation -> {
				dbMission.cancel(RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON);
				return dbMission;
			});

		RobotControlDispatchResult result = service.emergencyStop(emergencyCommand());

		assertThat(result.success()).isTrue();
		assertThat(result.missionId()).isEqualTo(6003L);
	}

	@Test
	@DisplayName("active mission lookup failure returns no active mission")
	void emergencyStop_noActiveMission_returnsFailure() {
		RobotControlDispatchService service = createService();
		when(controlPcClientProvider.getIfAvailable()).thenReturn(controlPcClient);
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.empty());
		when(missionService.findLatestInProgressMission(3001L)).thenReturn(Optional.empty());

		RobotControlDispatchResult result = service.emergencyStop(emergencyCommand());

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo(RobotControlDispatchService.ACTIVE_MISSION_NOT_FOUND_ERROR_CODE);
		verify(controlPcClient, never()).emergencyStop(any(EmergencyStopCommand.class));
	}

	private RobotControlDispatchService createService() {
		return new RobotControlDispatchService(
			controlPcClientProvider,
			missionRuntimeStateStoreProvider,
			tabletRuntimeStateStoreProvider,
			robotRuntimeStateStoreProvider,
			robotActionLogRepositoryProvider,
			controlRequestMapStoreProvider,
			missionService
		);
	}

	private RobotTaskDispatchCommand deliverCommand(Long missionId) {
		return new RobotTaskDispatchCommand(
			missionId,
			"ROBOT-01",
			7001L,
			3001L,
			101L,
			"TAB-05",
			12L,
			Intent.DELIVER_OBJECT,
			"water",
			"PATIENT_REACHABLE_AREA",
			null,
			null
		);
	}

	private EmergencyStopDispatchCommand emergencyCommand() {
		return new EmergencyStopDispatchCommand(
			"TAB-05",
			"ROBOT-01",
			null,
			3001L,
			101L,
			12L,
			"stop",
			null,
			null
		);
	}

	private Mission createMission(Long missionId, MissionStatus status) {
		Mission mission = Mission.create(7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		setField(mission, "missionId", missionId);
		setField(mission, "missionStatus", status);
		return mission;
	}

	private void stubControlPcReady() {
		when(controlPcClient.health(org.mockito.ArgumentMatchers.anyString())).thenReturn(new ControlHealthResult(true, "ready"));
	}

	private void stubRobotRuntime(RobotRuntimeStatus robotRuntimeStatus) {
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.of(new RobotRuntimeState(
			"ROBOT-01",
			robotRuntimeStatus,
			null,
			null,
			null,
			null
		)));
	}

	private ControlSubmitResult success(String taskStatus, String errorCode) {
		return new ControlSubmitResult(
			true,
			"ctrl-fake-id",
			taskStatus,
			"accepted",
			errorCode
		);
	}

	private ControlSubmitResult failure(String errorCode, String message) {
		return new ControlSubmitResult(
			false,
			"ctrl-fake-id",
			"FAILED",
			message,
			errorCode
		);
	}
}
