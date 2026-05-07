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
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.websocket.dto.payload.MissionProgressEventPayload;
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

@ExtendWith(MockitoExtension.class)
class ControlPcTaskEventProcessorTest {

	@Mock
	private ObjectProvider<ControlRequestMapStore> controlRequestMapStoreProvider;

	@Mock
	private ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;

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

	private ControlPcTaskEventProcessor createProcessor() {
		return new ControlPcTaskEventProcessor(
			controlRequestMapStoreProvider,
			missionRuntimeStateStoreProvider,
			robotRuntimeStateStoreProvider,
			robotActionLogRepositoryProvider,
			new ControlPcMissionWebSocketMapper(),
			missionWebSocketPublisher,
			missionService
		);
	}

	private UpdateRobotRuntimeStateCommand captureRobotRuntimeCommand() {
		ArgumentCaptor<UpdateRobotRuntimeStateCommand> captor =
			ArgumentCaptor.forClass(UpdateRobotRuntimeStateCommand.class);
		verify(robotRuntimeStateStore).update(captor.capture());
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
		return new ControlPcTaskEvent(
			missionId,
			robotId,
			"PICK_AND_DELIVER",
			taskStatus,
			"grasp",
			100,
			"message",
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
