package com.armi.project.controlpc.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;

import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.monitoring.ControlPcMetricsRecorder;
import com.armi.project.common.websocket.dto.payload.MissionProgressEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.controlpc.dto.ControlRequestMapEntry;
import com.armi.project.controlpc.mapper.ControlPcMissionWebSocketMapper;
import com.armi.project.controlpc.store.ControlRequestMapStore;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;
import com.armi.project.domain.robotactionlog.repository.RobotActionLogRepository;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

@ExtendWith(MockitoExtension.class)
class ControlPcTaskEventProcessorTest {

	@Mock
	private ObjectProvider<ControlRequestMapStore> controlRequestMapStoreProvider;

	@Mock
	private ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<RobotActionLogRepository> robotActionLogRepositoryProvider;

	@Mock
	private MissionWebSocketPublisher missionWebSocketPublisher;

	@Mock
	private MissionService missionService;

	@Mock
	private RobotRuntimeStateStore robotRuntimeStateStore;

	@Mock
	private ControlRequestMapStore controlRequestMapStore;

	@Mock
	private MissionRuntimeStateStore missionRuntimeStateStore;

	@Test
	@DisplayName("COMPLETED 이벤트는 RobotRuntime을 IDLE로 해제한다")
	void process_completedEvent_releasesRobotRuntime() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));

		processor.process(taskEvent(5001L, "ROBOT-01", "COMPLETED", null));

		UpdateRobotRuntimeStateCommand command = captureRobotRuntimeCommand();
		assertThat(command.robotId()).isEqualTo("ROBOT-01");
		assertThat(command.robotStatus()).isEqualTo(RobotRuntimeStatus.IDLE);
		assertThat(command.currentMissionId()).isNull();
		assertThat(command.lastTaskStatus()).isEqualTo(RobotTaskStatus.COMPLETED);
		assertThat(command.lastErrorCode()).isNull();
	}

	@Test
	@DisplayName("FAILED 이벤트는 RobotRuntime을 ERROR로 갱신한다")
	void process_failedEvent_marksRobotRuntimeError() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));

		processor.process(taskEvent(5001L, "ROBOT-01", "FAILED", "CONTROL_TIMEOUT"));

		UpdateRobotRuntimeStateCommand command = captureRobotRuntimeCommand();
		assertThat(command.robotStatus()).isEqualTo(RobotRuntimeStatus.ERROR);
		assertThat(command.currentMissionId()).isEqualTo(5001L);
		assertThat(command.lastTaskStatus()).isEqualTo(RobotTaskStatus.FAILED);
		assertThat(command.lastErrorCode()).isEqualTo("CONTROL_TIMEOUT");
	}

	@Test
	@DisplayName("SAFETY_STOP 이벤트는 ControlRequestMap의 robotId로 RobotRuntime을 STOPPED로 갱신한다")
	void process_safetyStopEvent_usesMappedRobotId() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(controlRequestMapStoreProvider.getIfAvailable()).thenReturn(controlRequestMapStore);
		when(controlRequestMapStore.findByControlRequestId("ctrl-1"))
			.thenReturn(Optional.of(controlRequestMapEntry()));
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));

		processor.process(taskEvent(5001L, null, "SAFETY_STOP", "ESTOP_TRIGGERED"));

		UpdateRobotRuntimeStateCommand command = captureRobotRuntimeCommand();
		assertThat(command.robotId()).isEqualTo("ROBOT-01");
		assertThat(command.robotStatus()).isEqualTo(RobotRuntimeStatus.STOPPED);
		assertThat(command.currentMissionId()).isEqualTo(5001L);
		assertThat(command.lastTaskStatus()).isEqualTo(RobotTaskStatus.SAFETY_STOP);
		assertThat(command.lastErrorCode()).isEqualTo("ESTOP_TRIGGERED");
	}

	@Test
	@DisplayName("ControlRequestMap으로 missionId를 복원하면 WebSocket payload에도 복원된 missionId를 담는다")
	void process_mappedMissionId_usesResolvedMissionIdInWebSocketPayload() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(controlRequestMapStoreProvider.getIfAvailable()).thenReturn(controlRequestMapStore);
		when(controlRequestMapStore.findByControlRequestId("ctrl-1"))
			.thenReturn(Optional.of(controlRequestMapEntry()));

		processor.process(taskEvent(null, "ROBOT-01", "EXECUTING", null));

		ArgumentCaptor<MissionProgressEventPayload> captor =
			ArgumentCaptor.forClass(MissionProgressEventPayload.class);
		verify(missionWebSocketPublisher).publishMissionProgress(org.mockito.ArgumentMatchers.eq(5001L), captor.capture());
		assertThat(captor.getValue().missionId()).isEqualTo(5001L);
	}

	@Test
	@DisplayName("ControlRequestMap으로 복원한 robotId를 WebSocket safety-stop payload에 담는다")
	void process_mappedRobotId_usesResolvedRobotIdInSafetyStopPayload() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(controlRequestMapStoreProvider.getIfAvailable()).thenReturn(controlRequestMapStore);
		when(controlRequestMapStore.findByControlRequestId("ctrl-1"))
			.thenReturn(Optional.of(controlRequestMapEntry()));
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));

		processor.process(taskEvent(null, null, "SAFETY_STOP", "ESTOP_TRIGGERED"));

		ArgumentCaptor<SafetyStopEventPayload> captor =
			ArgumentCaptor.forClass(SafetyStopEventPayload.class);
		verify(missionWebSocketPublisher).publishSafetyStop(org.mockito.ArgumentMatchers.eq(5001L), captor.capture());
		assertThat(captor.getValue().missionId()).isEqualTo(5001L);
		assertThat(captor.getValue().robotId()).isEqualTo("ROBOT-01");
	}

	@Test
	@DisplayName("ControlRequestMap으로 복원한 robotId를 MissionRuntime에도 반영한다")
	void process_mappedRobotId_updatesMissionRuntimeRobotId() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(controlRequestMapStoreProvider.getIfAvailable()).thenReturn(controlRequestMapStore);
		when(controlRequestMapStore.findByControlRequestId("ctrl-1"))
			.thenReturn(Optional.of(controlRequestMapEntry()));
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);

		processor.process(taskEvent(null, null, "EXECUTING", null));

		UpdateMissionRuntimeStateCommand command = captureMissionRuntimeCommand();
		assertThat(command.missionId()).isEqualTo(5001L);
		assertThat(command.robotId()).isEqualTo("ROBOT-01");
	}

	@Test
	@DisplayName("FAILED 이벤트 message가 없으면 errorCode를 DB 실패 사유로 사용한다")
	void process_failedEvent_usesErrorCodeAsDbFailureReasonWhenMessageMissing() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));

		processor.process(taskEventWithMessage(5001L, "ROBOT-01", "FAILED", "CONTROL_TIMEOUT", null));

		verify(missionService).failMission(
			org.mockito.ArgumentMatchers.any(Mission.class),
			org.mockito.ArgumentMatchers.eq("CONTROL_TIMEOUT")
		);
	}

	private ControlPcTaskEventProcessor createProcessor() {
		return new ControlPcTaskEventProcessor(
			controlRequestMapStoreProvider,
			missionRuntimeStateStoreProvider,
			robotRuntimeStateStoreProvider,
			tabletRuntimeStateStoreProvider,
			robotActionLogRepositoryProvider,
			new ControlPcMissionWebSocketMapper(),
			missionWebSocketPublisher,
			missionService,
			new ControlPcMetricsRecorder(new SimpleMeterRegistry())
		);
	}

	private UpdateRobotRuntimeStateCommand captureRobotRuntimeCommand() {
		ArgumentCaptor<UpdateRobotRuntimeStateCommand> captor =
			ArgumentCaptor.forClass(UpdateRobotRuntimeStateCommand.class);
		verify(robotRuntimeStateStore).update(captor.capture());
		return captor.getValue();
	}

	private UpdateMissionRuntimeStateCommand captureMissionRuntimeCommand() {
		ArgumentCaptor<UpdateMissionRuntimeStateCommand> captor =
			ArgumentCaptor.forClass(UpdateMissionRuntimeStateCommand.class);
		verify(missionRuntimeStateStore).update(captor.capture());
		return captor.getValue();
	}

	private Mission createMission(Long missionId, MissionStatus missionStatus) {
		Mission mission = Mission.create(7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		setField(mission, "missionId", missionId);
		setField(mission, "missionStatus", missionStatus);
		return mission;
	}

	private ControlRequestMapEntry controlRequestMapEntry() {
		return new ControlRequestMapEntry(
			"ctrl-1",
			5001L,
			7001L,
			3001L,
			"TAB-05",
			101L,
			12L,
			"ROBOT-01",
			OffsetDateTime.now()
		);
	}

	private ControlPcTaskEvent taskEvent(Long missionId, String robotId, String taskStatus, String errorCode) {
		return taskEventWithMessage(missionId, robotId, taskStatus, errorCode, "message");
	}

	private ControlPcTaskEvent taskEventWithMessage(
		Long missionId,
		String robotId,
		String taskStatus,
		String errorCode,
		String message
	) {
		return new ControlPcTaskEvent(
			missionId,
			robotId,
			"PICK_AND_DELIVER",
			taskStatus,
			"grasp",
			100,
			message,
			errorCode,
			null,
			"SUCCESS",
			0,
			null,
			null,
			null,
			null,
			null,
			"ctrl-1",
			null,
			null,
			null,
			null,
			null
		);
	}
}
