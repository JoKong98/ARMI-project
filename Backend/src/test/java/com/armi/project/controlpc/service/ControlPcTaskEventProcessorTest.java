package com.armi.project.controlpc.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.getField;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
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
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
import com.armi.project.common.websocket.publisher.StaffRobotWebSocketPublisher;
import com.armi.project.common.websocket.publisher.TabletWebSocketPublisher;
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
import com.armi.project.domain.robotactionlog.entity.RobotActionLog;
import com.armi.project.domain.robotactionlog.entity.RobotActionType;
import com.armi.project.domain.robotactionlog.entity.RobotErrorCode;
import com.armi.project.domain.robotactionlog.entity.RobotActionResult;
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
	private TabletWebSocketPublisher tabletWebSocketPublisher;

	@Mock
	private StaffRobotWebSocketPublisher staffRobotWebSocketPublisher;

	@Mock
	private MissionService missionService;

	@Mock
	private RobotMissionFailureCoordinator robotMissionFailureCoordinator;

	@Mock
	private RobotMissionFailureLogGate robotMissionFailureLogGate;

	@Mock
	private RobotRuntimeStateStore robotRuntimeStateStore;

	@Mock
	private ControlRequestMapStore controlRequestMapStore;

	@Mock
	private MissionRuntimeStateStore missionRuntimeStateStore;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

	@BeforeEach
	void setUp() {
		org.mockito.Mockito.lenient().when(tabletWebSocketPublisher.missionProgress(
			org.mockito.ArgumentMatchers.anyString(),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		)).thenReturn(true);
		org.mockito.Mockito.lenient().when(tabletWebSocketPublisher.missionFailed(
			org.mockito.ArgumentMatchers.anyString(),
			org.mockito.ArgumentMatchers.any(MissionFailedEventPayload.class)
		)).thenReturn(true);
		org.mockito.Mockito.lenient().when(tabletWebSocketPublisher.missionCompleted(
			org.mockito.ArgumentMatchers.anyString(),
			org.mockito.ArgumentMatchers.any(MissionCompletedEventPayload.class)
		)).thenReturn(true);
		org.mockito.Mockito.lenient().when(tabletWebSocketPublisher.missionCanceled(
			org.mockito.ArgumentMatchers.anyString(),
			org.mockito.ArgumentMatchers.any(MissionCanceledEventPayload.class)
		)).thenReturn(true);
		org.mockito.Mockito.lenient().when(tabletWebSocketPublisher.safetyStop(
			org.mockito.ArgumentMatchers.anyString(),
			org.mockito.ArgumentMatchers.any(SafetyStopEventPayload.class)
		)).thenReturn(true);
		org.mockito.Mockito.lenient().when(staffRobotWebSocketPublisher.publishStatusChanged(
			org.mockito.ArgumentMatchers.any(StaffRobotStatusEventPayload.class)
		)).thenReturn(true);
		org.mockito.Mockito.lenient().when(robotMissionFailureLogGate.shouldLogMissionlessHwError(
			org.mockito.ArgumentMatchers.anyString(),
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.anyLong()
		)).thenReturn(true);
	}

	@Test
	@DisplayName("COMPLETED 이벤트는 RobotRuntime을 IDLE로 해제한다")
	void process_completedEvent_releasesRobotRuntime() {
		ControlPcTaskEventProcessor processor = createProcessor();
		stubTerminalRuntimeStores();
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			taskEvent(5001L, "ROBOT-01", "COMPLETED", null)
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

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
		stubTerminalRuntimeStores();
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			taskEvent(5001L, "ROBOT-01", "FAILED", "CONTROL_TIMEOUT")
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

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
		stubTerminalRuntimeStores();
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			taskEvent(5001L, null, "SAFETY_STOP", "ESTOP_TRIGGERED")
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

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
	@DisplayName("Control PC mission event is also published to tablet topic")
	void process_mappedMissionEvent_publishesToTabletTopic() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(controlRequestMapStoreProvider.getIfAvailable()).thenReturn(controlRequestMapStore);
		when(controlRequestMapStore.findByControlRequestId("ctrl-1"))
			.thenReturn(Optional.of(controlRequestMapEntry()));

		processor.process(taskEvent(null, "ROBOT-01", "EXECUTING", null));

		ArgumentCaptor<MissionProgressEventPayload> captor =
			ArgumentCaptor.forClass(MissionProgressEventPayload.class);
		verify(tabletWebSocketPublisher).missionProgress(org.mockito.ArgumentMatchers.eq("TAB-05"), captor.capture());
		assertThat(captor.getValue().missionId()).isEqualTo(5001L);
	}

	@Test
	@DisplayName("ControlRequestMap으로 복원한 robotId를 WebSocket safety-stop payload에 담는다")
	void process_mappedRobotId_usesResolvedRobotIdInSafetyStopPayload() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(controlRequestMapStoreProvider.getIfAvailable()).thenReturn(controlRequestMapStore);
		when(controlRequestMapStore.findByControlRequestId("ctrl-1"))
			.thenReturn(Optional.of(controlRequestMapEntry()));
		stubTerminalRuntimeStores();
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));
		when(missionWebSocketPublisher.publishSafetyStop(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(true);

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			taskEvent(null, null, "SAFETY_STOP", "ESTOP_TRIGGERED")
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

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

	@Test
	@DisplayName("unknown task status is stored as UNKNOWN instead of null")
	void process_unknownTaskStatus_mapsToUnknown() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);

		processor.process(taskEvent(5001L, "ROBOT-01", "NOT_A_STATUS", null));

		UpdateMissionRuntimeStateCommand command = captureMissionRuntimeCommand();
		assertThat(command.taskStatus()).isEqualTo(RobotTaskStatus.UNKNOWN);
	}

	@Test
	@DisplayName("missionId/controlRequestId 없는 HW_ERROR는 로봇 미션 실패 coordinator로 위임한다")
	void process_missionlessHwError_delegatesRobotMissionFailure() {
		ControlPcTaskEventProcessor processor = createProcessor();
		ControlPcTaskEvent event = taskEventWithControlRequestId(
			null,
			"ROB-001",
			"HW_ERROR",
			"DIAGNOSTICS_TIMEOUT",
			"hardware error",
			null
		);

		processor.process(event);

		verify(robotMissionFailureLogGate).shouldLogMissionlessHwError(
			org.mockito.ArgumentMatchers.eq("ROB-001"),
			org.mockito.ArgumentMatchers.eq("DIAGNOSTICS_TIMEOUT"),
			org.mockito.ArgumentMatchers.anyLong()
		);
		verify(robotMissionFailureCoordinator).failActiveRobotMissionByHwError("ROB-001", event);
		verify(robotRuntimeStateStore, never()).update(org.mockito.ArgumentMatchers.any(UpdateRobotRuntimeStateCommand.class));
	}

	@Test
	@DisplayName("missionless IDLE event refreshes robot runtime without mission processing")
	void process_missionlessIdleEvent_updatesRobotRuntimeOnly() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);

		processor.process(taskEventWithControlRequestId(null, "ROBOT-01", "IDLE", null, null));

		UpdateRobotRuntimeStateCommand command = captureRobotRuntimeCommand();
		assertThat(command.robotId()).isEqualTo("ROBOT-01");
		assertThat(command.robotStatus()).isEqualTo(RobotRuntimeStatus.IDLE);
		assertThat(command.currentMissionId()).isNull();
		assertThat(command.lastTaskStatus()).isEqualTo(RobotTaskStatus.UNKNOWN);
	}

	@Test
	@DisplayName("missionless READY event publishes staff robot status instead of mission topic")
	void process_missionlessReadyEvent_publishesStaffRobotStatusOnly() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);

		processor.process(taskEventWithControlRequestId(null, "ROBOT-01", "READY", null, null, null));

		UpdateRobotRuntimeStateCommand command = captureRobotRuntimeCommand();
		assertThat(command.robotStatus()).isEqualTo(RobotRuntimeStatus.IDLE);
		assertThat(command.lastTaskStatus()).isEqualTo(RobotTaskStatus.READY);
		ArgumentCaptor<StaffRobotStatusEventPayload> captor =
			ArgumentCaptor.forClass(StaffRobotStatusEventPayload.class);
		verify(staffRobotWebSocketPublisher).publishStatusChanged(captor.capture());
		assertThat(captor.getValue().robotId()).isEqualTo("ROBOT-01");
		assertThat(captor.getValue().taskStatus()).isEqualTo("READY");
		assertThat(captor.getValue().displayStatus()).isEqualTo("IDLE");
		assertThat(captor.getValue().robotStatus()).isEqualTo("ACTIVE");
		assertThat(captor.getValue().online()).isTrue();
		verify(missionWebSocketPublisher, never()).publishMissionProgress(
			org.mockito.ArgumentMatchers.anyLong(),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		);
	}

	@Test
	@DisplayName("repeated missionless READY telemetry is not republished to FE")
	void process_repeatedMissionlessReadyEvent_skipsDuplicateStaffRobotStatus() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);

		ControlPcTaskEvent event = taskEventWithControlRequestId(null, "ROBOT-01", "READY", null, null, null);
		processor.process(event);
		processor.process(event);

		verify(staffRobotWebSocketPublisher, times(1)).publishStatusChanged(
			org.mockito.ArgumentMatchers.any(StaffRobotStatusEventPayload.class)
		);
	}

	@Test
	@DisplayName("missionless IDLE heartbeat skips robot runtime update inside 30 second refresh window")
	void process_missionlessIdleHeartbeat_skipsRobotRuntimeWithinThrottle() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.of(new RobotRuntimeState(
			"ROBOT-01",
			RobotRuntimeStatus.IDLE,
			null,
			RobotTaskStatus.UNKNOWN,
			null,
			OffsetDateTime.now()
		)));

		processor.process(taskEventWithControlRequestId(null, "ROBOT-01", "IDLE", null, null, null));

		verify(robotRuntimeStateStore, never()).update(org.mockito.ArgumentMatchers.any());
	}

	@Test
	@DisplayName("robot status change updates robot runtime even inside 30 second refresh window")
	void process_robotStatusChanged_updatesWithinThrottle() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.of(new RobotRuntimeState(
			"ROBOT-01",
			RobotRuntimeStatus.IDLE,
			null,
			RobotTaskStatus.UNKNOWN,
			null,
			OffsetDateTime.now()
		)));

		processor.process(taskEventWithControlRequestId(null, "ROBOT-01", "FAILED", "HW_ERROR", "failed", null));

		UpdateRobotRuntimeStateCommand command = captureRobotRuntimeCommand();
		assertThat(command.robotStatus()).isEqualTo(RobotRuntimeStatus.ERROR);
		assertThat(command.lastErrorCode()).isEqualTo("HW_ERROR");
	}

	@Test
	@DisplayName("mission progress-only update is skipped inside 1 second runtime throttle")
	void process_missionProgressOnly_skipsRuntimeWithinOneSecond() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			10,
			"message",
			RobotTaskStatus.EXECUTING,
			"grasp",
			null,
			0,
			OffsetDateTime.now()
		)));

		processor.process(progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 11, "message", null, 0));

		verify(missionRuntimeStateStore, never()).update(org.mockito.ArgumentMatchers.any());
	}

	@Test
	@DisplayName("mission progress-only update is stored after 1 second runtime throttle")
	void process_missionProgressOnly_updatesRuntimeAfterOneSecond() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			10,
			"message",
			RobotTaskStatus.EXECUTING,
			"grasp",
			null,
			0,
			OffsetDateTime.now().minusSeconds(2)
		)));

		processor.process(progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 11, "message", null, 0));

		UpdateMissionRuntimeStateCommand command = captureMissionRuntimeCommand();
		assertThat(command.progressPercent()).isEqualTo(11);
	}

	@Test
	@DisplayName("mission task status change updates runtime immediately")
	void process_missionTaskStatusChanged_updatesRuntimeImmediately() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			10,
			"message",
			RobotTaskStatus.EXECUTING,
			"grasp",
			null,
			0,
			OffsetDateTime.now()
		)));

		processor.process(progressEvent(5001L, "ROBOT-01", "PICKED", "grasp", 10, "message", null, 0));

		UpdateMissionRuntimeStateCommand command = captureMissionRuntimeCommand();
		assertThat(command.taskStatus()).isEqualTo(RobotTaskStatus.PICKED);
	}

	@Test
	@DisplayName("WebSocket progress-only event is throttled by last published time")
	void process_progressOnly_skipsWebSocketWithinOneSecondByLastPublishedAt() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			10,
			"message",
			RobotTaskStatus.EXECUTING,
			"grasp",
			null,
			0,
			OffsetDateTime.now().minusSeconds(2)
		)));
		when(missionWebSocketPublisher.publishMissionProgress(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		)).thenReturn(true);

		processor.process(progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 10, "message", null, 0));
		processor.process(progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 11, "message", null, 0));

		verify(missionWebSocketPublisher, times(1)).publishMissionProgress(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		);
	}

	@Test
	@DisplayName("WebSocket publishes throttled progress after interval even when Redis already stored that progress")
	void process_progressStoredButNotPublished_republishesSameProgressAfterThrottle() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionWebSocketPublisher.publishMissionProgress(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		)).thenReturn(true);

		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			10,
			"message",
			RobotTaskStatus.EXECUTING,
			"grasp",
			null,
			0,
			OffsetDateTime.now().minusSeconds(2)
		)));
		processor.process(progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 10, "message", null, 0));

		processor.process(progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 11, "message", null, 0));

		putLastWebSocketPublishedAt(processor, 5001L, OffsetDateTime.now().minusSeconds(2));
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			11,
			"message",
			RobotTaskStatus.EXECUTING,
			"grasp",
			null,
			0,
			OffsetDateTime.now()
		)));

		processor.process(progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 11, "message", null, 0));

		verify(missionWebSocketPublisher, times(2)).publishMissionProgress(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		);
	}

	@Test
	@DisplayName("failed WebSocket publish does not update publish snapshot and retries same event")
	void process_publishFailure_doesNotMarkSnapshotAndRetriesSameEvent() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			10,
			"message",
			RobotTaskStatus.EXECUTING,
			"grasp",
			null,
			0,
			OffsetDateTime.now()
		)));
		when(missionWebSocketPublisher.publishMissionProgress(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		)).thenReturn(false);

		ControlPcTaskEvent event = progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 10, "message", null, 0);
		processor.process(event);
		processor.process(event);

		verify(missionWebSocketPublisher, times(2)).publishMissionProgress(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		);
	}

	@Test
	@DisplayName("message-only change is ignored for WebSocket dedup")
	void process_messageOnlyChange_skipsWebSocket() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			10,
			"message",
			RobotTaskStatus.EXECUTING,
			"grasp",
			null,
			0,
			OffsetDateTime.now().minusSeconds(2)
		)));
		when(missionWebSocketPublisher.publishMissionProgress(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		)).thenReturn(true);

		processor.process(progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 10, "message", null, 0));
		processor.process(progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 10, "new message", null, 0));

		verify(missionWebSocketPublisher, times(1)).publishMissionProgress(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		);
	}

	@Test
	@DisplayName("WebSocket status change publishes even inside progress throttle")
	void process_statusChanged_publishesWebSocketEvenWithinThrottle() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			10,
			"message",
			RobotTaskStatus.EXECUTING,
			"grasp",
			null,
			0,
			OffsetDateTime.now()
		)));
		when(missionWebSocketPublisher.publishMissionProgress(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		)).thenReturn(true);

		processor.process(progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 10, "message", null, 0));
		processor.process(progressEvent(5001L, "ROBOT-01", "PICKED", "grasp", 10, "message", null, 0));

		verify(missionWebSocketPublisher, times(2)).publishMissionProgress(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any(MissionProgressEventPayload.class)
		);
	}

	@Test
	@DisplayName("terminal event always passes runtime and WebSocket throttle")
	void process_completedEvent_alwaysPassesThrottleAndClearsLastPublishedAt() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			100,
			"message",
			RobotTaskStatus.COMPLETED,
			"completed",
			null,
			0,
			OffsetDateTime.now()
		)));
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.empty());
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));
		when(missionWebSocketPublisher.publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(true);
		putLastWebSocketPublishedAt(processor, 5001L, OffsetDateTime.now());

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			progressEvent(5001L, "ROBOT-01", "COMPLETED", "completed", 100, "done", null, 0)
		);

		verify(missionWebSocketPublisher, never()).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
		assertThat(synchronizations).hasSize(1);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

		org.mockito.InOrder inOrder = org.mockito.Mockito.inOrder(
			missionRuntimeStateStore,
			robotRuntimeStateStore,
			tabletRuntimeStateStore,
			missionWebSocketPublisher
		);
		inOrder.verify(missionRuntimeStateStore).update(org.mockito.ArgumentMatchers.any());
		inOrder.verify(robotRuntimeStateStore).update(org.mockito.ArgumentMatchers.any());
		inOrder.verify(tabletRuntimeStateStore).update(org.mockito.ArgumentMatchers.any());
		inOrder.verify(missionWebSocketPublisher).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
		verify(missionWebSocketPublisher).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
		assertThat(hasWebSocketPublishedState(processor, 5001L)).isTrue();
	}

	@Test
	@DisplayName("terminal publish failure keeps publish gate state for retry")
	void process_completedEvent_publishFailureDoesNotCleanupGateState() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			100,
			"message",
			RobotTaskStatus.COMPLETED,
			"completed",
			null,
			0,
			OffsetDateTime.now()
		)));
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.empty());
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));
		when(missionWebSocketPublisher.publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(false);
		putLastWebSocketPublishedAt(processor, 5001L, OffsetDateTime.now());

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			progressEvent(5001L, "ROBOT-01", "COMPLETED", "completed", 100, "done", null, 0)
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

		verify(missionWebSocketPublisher).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
		assertThat(hasWebSocketPublishedState(processor, 5001L)).isTrue();
	}

	@Test
	@DisplayName("terminal DB finalization failure does not register afterCommit publish")
	void process_completedEvent_dbFinalizationFailureDoesNotRegisterAfterCommit() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			100,
			"message",
			RobotTaskStatus.COMPLETED,
			"completed",
			null,
			0,
			OffsetDateTime.now()
		)));
		when(missionService.getMission(5001L)).thenThrow(new IllegalStateException("db down"));

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			progressEvent(5001L, "ROBOT-01", "COMPLETED", "completed", 100, "done", null, 0)
		);

		assertThat(synchronizations).isEmpty();
		verify(missionWebSocketPublisher, never()).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
	}

	@Test
	@DisplayName("already terminal duplicate skips mission update and afterCommit publish")
	void process_completedEvent_alreadyTerminalDuplicateSkipsMissionAndAfterCommit() {
		ControlPcTaskEventProcessor processor = createProcessor();
		RobotActionLogRepository actionLogRepository = org.mockito.Mockito.mock(RobotActionLogRepository.class);
		RobotActionLog actionLog = terminalActionLog("already detailed terminal message");
		when(robotActionLogRepositoryProvider.getIfAvailable()).thenReturn(actionLogRepository);
		when(actionLogRepository.findByControlRequestId("ctrl-1")).thenReturn(Optional.of(actionLog));
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.COMPLETED));
		putTerminalPublishedMarker(processor, "COMPLETED", null);

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			progressEvent(5001L, "ROBOT-01", "COMPLETED", "completed", 100, "done", null, 0)
		);

		assertThat(synchronizations).isEmpty();
		verify(actionLogRepository, never()).save(org.mockito.ArgumentMatchers.any());
		verify(missionService, never()).changeStatus(
			org.mockito.ArgumentMatchers.any(Mission.class),
			org.mockito.ArgumentMatchers.any(MissionStatus.class)
		);
		verify(missionRuntimeStateStore, never()).update(org.mockito.ArgumentMatchers.any());
		verify(missionWebSocketPublisher, never()).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
	}

	@Test
	@DisplayName("already terminal duplicate supplements action log when final info is missing")
	void process_completedEvent_alreadyTerminalDuplicateSupplementsMissingActionLogFinalInfo() {
		ControlPcTaskEventProcessor processor = createProcessor();
		RobotActionLogRepository actionLogRepository = org.mockito.Mockito.mock(RobotActionLogRepository.class);
		RobotActionLog actionLog = RobotActionLog.create(5001L, "ROBOT-01", RobotActionType.PICK_AND_PLACE);
		actionLog.assignControlRequestId("ctrl-1");
		when(robotActionLogRepositoryProvider.getIfAvailable()).thenReturn(actionLogRepository);
		when(actionLogRepository.findByControlRequestId("ctrl-1")).thenReturn(Optional.of(actionLog));
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.FAILED));
		putTerminalPublishedMarker(processor, "FAILED", "HW_ERROR");

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			progressEvent(5001L, "ROBOT-01", "FAILED", "failed", 80, "hardware failed with detail", "HW_ERROR", 1)
		);

		assertThat(synchronizations).isEmpty();
		verify(actionLogRepository).save(actionLog);
		assertThat(actionLog.getResult()).isEqualTo(RobotActionResult.FAIL);
		assertThat(actionLog.getTaskStatus()).isEqualTo(RobotTaskStatus.FAILED);
		assertThat(actionLog.getErrorCode()).isEqualTo(RobotErrorCode.HW_ERROR);
		assertThat(actionLog.getErrorDetails()).isEqualTo("hardware failed with detail");
		verify(missionRuntimeStateStore, never()).update(org.mockito.ArgumentMatchers.any());
		verify(missionWebSocketPublisher, never()).publishMissionFailed(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
	}

	@Test
	@DisplayName("already terminal duplicate without published marker retries WebSocket once")
	void terminal_duplicateAlreadyTerminal_withoutPublishedMarker_retriesWebSocket() {
		ControlPcTaskEventProcessor processor = createProcessor();
		RobotActionLogRepository actionLogRepository = org.mockito.Mockito.mock(RobotActionLogRepository.class);
		RobotActionLog actionLog = terminalActionLog("already detailed terminal message");
		when(robotActionLogRepositoryProvider.getIfAvailable()).thenReturn(actionLogRepository);
		when(actionLogRepository.findByControlRequestId("ctrl-1")).thenReturn(Optional.of(actionLog));
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.COMPLETED));
		when(missionWebSocketPublisher.publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(true);

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			progressEvent(5001L, "ROBOT-01", "COMPLETED", "completed", 100, "done", null, 0)
		);

		assertThat(synchronizations).hasSize(1);
		verify(actionLogRepository, never()).save(org.mockito.ArgumentMatchers.any());
		verify(missionService, never()).changeStatus(
			org.mockito.ArgumentMatchers.any(Mission.class),
			org.mockito.ArgumentMatchers.any(MissionStatus.class)
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);
		verify(missionRuntimeStateStore, never()).update(org.mockito.ArgumentMatchers.any());
		verify(missionWebSocketPublisher).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
		assertThat(hasWebSocketPublishedState(processor, 5001L)).isTrue();
	}

	@Test
	@DisplayName("terminal Redis final update failure does not block WebSocket publish")
	void process_completedEvent_redisFailureStillPublishesWebSocket() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(null);
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));
		when(missionWebSocketPublisher.publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(true);
		putLastWebSocketPublishedAt(processor, 5001L, OffsetDateTime.now());

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			progressEvent(5001L, "ROBOT-01", "COMPLETED", "completed", 100, "done", null, 0)
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

		verify(missionWebSocketPublisher).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
		assertThat(hasWebSocketPublishedState(processor, 5001L)).isTrue();
	}

	@Test
	@DisplayName("terminal Redis final update retries bounded times before WebSocket publish")
	void process_completedEvent_redisFailureRetriesBeforePublish() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			100,
			"message",
			RobotTaskStatus.COMPLETED,
			"completed",
			null,
			0,
			OffsetDateTime.now()
		)));
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.empty());
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));
		when(missionWebSocketPublisher.publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(true);
		org.mockito.Mockito.doThrow(new IllegalStateException("redis down"))
			.doNothing()
			.when(missionRuntimeStateStore)
			.update(org.mockito.ArgumentMatchers.any(UpdateMissionRuntimeStateCommand.class));

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			progressEvent(5001L, "ROBOT-01", "COMPLETED", "completed", 100, "done", null, 0)
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

		verify(missionRuntimeStateStore, times(2)).update(
			org.mockito.ArgumentMatchers.any(UpdateMissionRuntimeStateCommand.class)
		);
		verify(missionWebSocketPublisher).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
	}

	@Test
	@DisplayName("safety stop uses the same afterCommit terminal publish policy")
	void process_safetyStopEvent_publishesAfterCommit() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			100,
			"message",
			RobotTaskStatus.SAFETY_STOP,
			"safety",
			"ESTOP",
			0,
			OffsetDateTime.now()
		)));
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.empty());
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));
		when(missionWebSocketPublisher.publishSafetyStop(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(true);

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			progressEvent(5001L, "ROBOT-01", "SAFETY_STOP", "safety", 100, "stopped", "ESTOP", 0)
		);

		verify(missionWebSocketPublisher, never()).publishSafetyStop(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

		verify(missionWebSocketPublisher).publishSafetyStop(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
	}

	@Test
	@DisplayName("terminal publish is held when transaction synchronization is unavailable")
	void process_completedEvent_withoutSynchronizationDoesNotPublish() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			100,
			"message",
			RobotTaskStatus.COMPLETED,
			"completed",
			null,
			0,
			OffsetDateTime.now()
		)));
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));

		processor.process(progressEvent(5001L, "ROBOT-01", "COMPLETED", "completed", 100, "done", null, 0));

		verify(missionWebSocketPublisher, never()).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		);
		verify(missionRuntimeStateStore, never()).update(org.mockito.ArgumentMatchers.any());
	}

	@Test
	@DisplayName("metric records every event even when runtime and WebSocket are skipped")
	void process_metricRecordsEveryEventEvenWhenRuntimeAndWebSocketSkipped() {
		ControlPcMetricsRecorder metricsRecorder = org.mockito.Mockito.mock(ControlPcMetricsRecorder.class);
		ControlPcTaskEventProcessor processor = createProcessor(metricsRecorder);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			10,
			"message",
			RobotTaskStatus.EXECUTING,
			"grasp",
			null,
			0,
			OffsetDateTime.now()
		)));
		putLastWebSocketPublishedAt(processor, 5001L, OffsetDateTime.now());

		ControlPcTaskEvent event = progressEvent(5001L, "ROBOT-01", "EXECUTING", "grasp", 10, "message", null, 0);
		processor.process(event);
		processor.process(event);

		verify(metricsRecorder, times(2)).recordTaskEvent(event);
	}

	@Test
	@DisplayName("CANCELED event payload includes task status details")
	void process_canceledEvent_includesTaskStatusDetailsInPayload() {
		ControlPcTaskEventProcessor processor = createProcessor();
		stubTerminalRuntimeStores();
		when(missionService.getMission(5001L)).thenReturn(createMission(5001L, MissionStatus.IN_PROGRESS));
		when(missionWebSocketPublisher.publishCanceled(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(true);

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			taskEventWithMessage(5001L, "ROBOT-01", "CANCELED", "USER_CANCELED", "cancelled")
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

		ArgumentCaptor<MissionCanceledEventPayload> captor =
			ArgumentCaptor.forClass(MissionCanceledEventPayload.class);
		verify(missionWebSocketPublisher).publishCanceled(org.mockito.ArgumentMatchers.eq(5001L), captor.capture());
		assertThat(captor.getValue().taskStatus()).isEqualTo("CANCELED");
		assertThat(captor.getValue().currentStep()).isEqualTo("grasp");
		assertThat(captor.getValue().errorCode()).isEqualTo("USER_CANCELED");
		assertThat(captor.getValue().retryCount()).isZero();
		assertThat(captor.getValue().message()).isEqualTo("cancelled");
	}

	@Test
	@DisplayName("RETURN_HOME progress updates runtime and publishes WebSocket payload")
	void returnHomeProgress_updatesRuntimeAndPublishes() {
		ControlPcTaskEventProcessor processor = createProcessor();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5010L)).thenReturn(Optional.of(returnHomeRuntimeState(
			10,
			"returning",
			RobotTaskStatus.EXECUTING,
			"return_home",
			null,
			0,
			OffsetDateTime.now().minusSeconds(2)
		)));
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());

		processor.process(returnHomeEvent("EXECUTING", "return_home", 30, "returning", null, 0));

		UpdateMissionRuntimeStateCommand command = captureMissionRuntimeCommand();
		assertThat(command.missionId()).isEqualTo(5010L);
		assertThat(command.intent()).isEqualTo(Intent.RETURN_HOME);
		assertThat(command.taskStatus()).isEqualTo(RobotTaskStatus.EXECUTING);
		ArgumentCaptor<MissionProgressEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(MissionProgressEventPayload.class);
		verify(missionWebSocketPublisher).publishMissionProgress(
			org.mockito.ArgumentMatchers.eq(5010L),
			payloadCaptor.capture()
		);
		assertThat(payloadCaptor.getValue().taskType()).isEqualTo("RETURN_HOME");
	}

	@Test
	@DisplayName("RETURN_HOME completed event finalizes mission")
	void returnHomeCompleted_finalizesMission() {
		ControlPcTaskEventProcessor processor = createProcessor();
		stubReturnHomeTerminalRuntimeStores();
		Mission mission = createReturnHomeMission(5010L, MissionStatus.IN_PROGRESS);
		when(missionService.getMission(5010L)).thenReturn(mission);
		when(missionWebSocketPublisher.publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5010L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(true);

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			returnHomeEvent("COMPLETED", "home", 100, "completed", null, 0)
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

		verify(missionService).changeStatus(mission, MissionStatus.COMPLETED);
		verify(missionWebSocketPublisher).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5010L),
			org.mockito.ArgumentMatchers.any(MissionCompletedEventPayload.class)
		);
	}

	@Test
	@DisplayName("RETURN_HOME failed event finalizes mission as FAILED")
	void returnHomeFailed_finalizesMissionAsFailed() {
		ControlPcTaskEventProcessor processor = createProcessor();
		stubReturnHomeTerminalRuntimeStores();
		Mission mission = createReturnHomeMission(5010L, MissionStatus.IN_PROGRESS);
		when(missionService.getMission(5010L)).thenReturn(mission);
		when(missionWebSocketPublisher.publishMissionFailed(
			org.mockito.ArgumentMatchers.eq(5010L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(true);

		List<TransactionSynchronization> synchronizations = processWithSynchronization(
			processor,
			returnHomeEvent("FAILED", "home", 80, "return failed", "CONTROL_TIMEOUT", 0)
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

		verify(missionService).failMission(mission, "return failed");
		verify(missionWebSocketPublisher).publishMissionFailed(
			org.mockito.ArgumentMatchers.eq(5010L),
			org.mockito.ArgumentMatchers.any(MissionFailedEventPayload.class)
		);
	}

	@Test
	@DisplayName("RETURN_HOME duplicate terminal event does not finalize twice")
	void returnHomeDuplicateTerminal_doesNotFinalizeTwice() {
		ControlPcTaskEventProcessor processor = createProcessor();
		stubReturnHomeTerminalRuntimeStores();
		Mission inProgress = createReturnHomeMission(5010L, MissionStatus.IN_PROGRESS);
		Mission completed = createReturnHomeMission(5010L, MissionStatus.COMPLETED);
		when(missionService.getMission(5010L)).thenReturn(inProgress, completed);
		when(missionWebSocketPublisher.publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5010L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(true);

		List<TransactionSynchronization> first = processWithSynchronization(
			processor,
			returnHomeEvent("COMPLETED", "home", 100, "completed", null, 0)
		);
		first.forEach(TransactionSynchronization::afterCommit);
		List<TransactionSynchronization> second = processWithSynchronization(
			processor,
			returnHomeEvent("COMPLETED", "home", 100, "completed", null, 0)
		);
		second.forEach(TransactionSynchronization::afterCommit);

		verify(missionService, times(1)).changeStatus(inProgress, MissionStatus.COMPLETED);
		verify(missionWebSocketPublisher, times(1)).publishMissionCompleted(
			org.mockito.ArgumentMatchers.eq(5010L),
			org.mockito.ArgumentMatchers.any(MissionCompletedEventPayload.class)
		);
	}

	@Test
	@DisplayName("disconnect marks robot OFFLINE and fails active mission")
	void handleRobotDisconnected_activeMission_failsMissionAndKeepsRobotOffline() {
		ControlPcTaskEventProcessor processor = createProcessor();
		Mission mission = createMission(5001L, MissionStatus.IN_PROGRESS);
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.of(new RobotRuntimeState(
			"ROBOT-01",
			RobotRuntimeStatus.EXECUTING,
			5001L,
			RobotTaskStatus.EXECUTING,
			null,
			OffsetDateTime.now()
		)));
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntimeState(
			10,
			"message",
			RobotTaskStatus.EXECUTING,
			"grpc_disconnected",
			ControlPcTaskEventProcessor.ROBOT_DISCONNECTED_ERROR_CODE,
			0,
			OffsetDateTime.now()
		)));
		when(missionService.getMission(5001L)).thenReturn(mission);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.empty());
		when(missionWebSocketPublisher.publishMissionFailed(
			org.mockito.ArgumentMatchers.eq(5001L),
			org.mockito.ArgumentMatchers.any()
		)).thenReturn(true);

		List<TransactionSynchronization> synchronizations = runWithSynchronization(
			() -> processor.handleRobotDisconnected("ROBOT-01")
		);
		synchronizations.forEach(TransactionSynchronization::afterCommit);

		verify(missionService).failMission(mission, "로봇 제어 PC 연결이 끊겼습니다.");
		ArgumentCaptor<MissionFailedEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(MissionFailedEventPayload.class);
		verify(missionWebSocketPublisher).publishMissionFailed(
			org.mockito.ArgumentMatchers.eq(5001L),
			payloadCaptor.capture()
		);
		assertThat(payloadCaptor.getValue().taskStatus()).isEqualTo("FAILED");
		assertThat(payloadCaptor.getValue().errorCode()).isEqualTo(ControlPcTaskEventProcessor.ROBOT_DISCONNECTED_ERROR_CODE);

		ArgumentCaptor<UpdateRobotRuntimeStateCommand> robotCaptor =
			ArgumentCaptor.forClass(UpdateRobotRuntimeStateCommand.class);
		verify(robotRuntimeStateStore, org.mockito.Mockito.atLeastOnce()).update(robotCaptor.capture());
		List<UpdateRobotRuntimeStateCommand> commands = robotCaptor.getAllValues();
		UpdateRobotRuntimeStateCommand offlineCommand = commands.get(commands.size() - 1);
		assertThat(offlineCommand.robotStatus()).isEqualTo(RobotRuntimeStatus.OFFLINE);
		assertThat(offlineCommand.currentMissionId()).isEqualTo(5001L);
		assertThat(offlineCommand.lastTaskStatus()).isEqualTo(RobotTaskStatus.FAILED);
		assertThat(offlineCommand.lastErrorCode()).isEqualTo(ControlPcTaskEventProcessor.ROBOT_DISCONNECTED_ERROR_CODE);
	}

	private ControlPcTaskEventProcessor createProcessor() {
		return createProcessor(new ControlPcMetricsRecorder(new SimpleMeterRegistry()));
	}

	private ControlPcTaskEventProcessor createProcessor(ControlPcMetricsRecorder metricsRecorder) {
		return new ControlPcTaskEventProcessor(
			missionRuntimeStateStoreProvider,
			robotRuntimeStateStoreProvider,
			tabletRuntimeStateStoreProvider,
			robotActionLogRepositoryProvider,
			new ControlPcMissionWebSocketMapper(),
			missionWebSocketPublisher,
			tabletWebSocketPublisher,
			staffRobotWebSocketPublisher,
			missionService,
			metricsRecorder,
			new ControlPcEventLogGate(),
			new MissionWebSocketPublishGate(),
			new ControlPcMissionContextResolver(controlRequestMapStoreProvider, missionRuntimeStateStoreProvider),
			new ControlPcRuntimeUpdater(robotRuntimeStateStoreProvider, tabletRuntimeStateStoreProvider),
			robotMissionFailureCoordinator,
			robotMissionFailureLogGate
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

	private void stubTerminalRuntimeStores() {
		org.mockito.Mockito.lenient().when(missionRuntimeStateStoreProvider.getIfAvailable())
			.thenReturn(missionRuntimeStateStore);
		org.mockito.Mockito.lenient().when(missionRuntimeStateStore.findByMissionId(5001L))
			.thenReturn(Optional.of(missionRuntimeState(
				100,
				"message",
				RobotTaskStatus.COMPLETED,
				"completed",
				null,
				0,
				OffsetDateTime.now()
			)));
		org.mockito.Mockito.lenient().when(robotRuntimeStateStoreProvider.getIfAvailable())
			.thenReturn(robotRuntimeStateStore);
		org.mockito.Mockito.lenient().when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());
		org.mockito.Mockito.lenient().when(tabletRuntimeStateStoreProvider.getIfAvailable())
			.thenReturn(tabletRuntimeStateStore);
		org.mockito.Mockito.lenient().when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.empty());
	}

	private void stubReturnHomeTerminalRuntimeStores() {
		org.mockito.Mockito.lenient().when(missionRuntimeStateStoreProvider.getIfAvailable())
			.thenReturn(missionRuntimeStateStore);
		org.mockito.Mockito.lenient().when(missionRuntimeStateStore.findByMissionId(5010L))
			.thenReturn(Optional.of(returnHomeRuntimeState(
				100,
				"message",
				RobotTaskStatus.COMPLETED,
				"home",
				null,
				0,
				OffsetDateTime.now()
			)));
		org.mockito.Mockito.lenient().when(robotRuntimeStateStoreProvider.getIfAvailable())
			.thenReturn(robotRuntimeStateStore);
		org.mockito.Mockito.lenient().when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());
		org.mockito.Mockito.lenient().when(tabletRuntimeStateStoreProvider.getIfAvailable())
			.thenReturn(tabletRuntimeStateStore);
		org.mockito.Mockito.lenient().when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.empty());
	}

	private Mission createMission(Long missionId, MissionStatus missionStatus) {
		Mission mission = Mission.create(7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		setField(mission, "missionId", missionId);
		setField(mission, "missionStatus", missionStatus);
		return mission;
	}

	private Mission createReturnHomeMission(Long missionId, MissionStatus missionStatus) {
		Mission mission = Mission.create(
			7010L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.RETURN_HOME,
			InputType.QUICK_BUTTON
		);
		setField(mission, "missionId", missionId);
		setField(mission, "missionStatus", missionStatus);
		return mission;
	}

	private RobotActionLog terminalActionLog(String message) {
		RobotActionLog actionLog = RobotActionLog.create(5001L, "ROBOT-01", RobotActionType.PICK_AND_PLACE);
		actionLog.assignControlRequestId("ctrl-1");
		actionLog.recordResult(RobotActionResult.SUCCESS, RobotTaskStatus.COMPLETED, message, null, 0);
		return actionLog;
	}

	private MissionRuntimeState missionRuntimeState(
		Integer progressPercent,
		String message,
		RobotTaskStatus taskStatus,
		String currentStep,
		String errorCode,
		Integer retryCount,
		OffsetDateTime updatedAt
	) {
		return new MissionRuntimeState(
			5001L,
			7001L,
			3001L,
			101L,
			"TAB-05",
			12L,
			"ROBOT-01",
			Intent.DELIVER_OBJECT,
			MissionStatus.IN_PROGRESS,
			null,
			currentStep,
			progressPercent,
			null,
			null,
			taskStatus,
			message,
			errorCode,
			retryCount,
			errorCode != null ? errorCode : message,
			updatedAt
		);
	}

	private MissionRuntimeState returnHomeRuntimeState(
		Integer progressPercent,
		String message,
		RobotTaskStatus taskStatus,
		String currentStep,
		String errorCode,
		Integer retryCount,
		OffsetDateTime updatedAt
	) {
		return new MissionRuntimeState(
			5010L,
			7010L,
			3001L,
			101L,
			"TAB-05",
			12L,
			"ROBOT-01",
			Intent.RETURN_HOME,
			MissionStatus.IN_PROGRESS,
			null,
			currentStep,
			progressPercent,
			null,
			null,
			taskStatus,
			message,
			errorCode,
			retryCount,
			errorCode != null ? errorCode : message,
			updatedAt
		);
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
		return taskEventWithControlRequestId(missionId, robotId, taskStatus, errorCode, message, "ctrl-1");
	}

	private ControlPcTaskEvent taskEventWithControlRequestId(
		Long missionId,
		String robotId,
		String taskStatus,
		String errorCode,
		String message
	) {
		return taskEventWithControlRequestId(missionId, robotId, taskStatus, errorCode, message, "ctrl-1");
	}

	private ControlPcTaskEvent taskEventWithControlRequestId(
		Long missionId,
		String robotId,
		String taskStatus,
		String errorCode,
		String message,
		String controlRequestId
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
			controlRequestId,
			null,
			null,
			null,
			null,
			null
		);
	}

	private ControlPcTaskEvent progressEvent(
		Long missionId,
		String robotId,
		String taskStatus,
		String currentStep,
		Integer progressPercent,
		String message,
		String errorCode,
		Integer retryCount
	) {
		return new ControlPcTaskEvent(
			missionId,
			robotId,
			"PICK_AND_DELIVER",
			taskStatus,
			currentStep,
			progressPercent,
			message,
			errorCode,
			null,
			"SUCCESS",
			retryCount,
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

	private ControlPcTaskEvent returnHomeEvent(
		String taskStatus,
		String currentStep,
		Integer progressPercent,
		String message,
		String errorCode,
		Integer retryCount
	) {
		return new ControlPcTaskEvent(
			5010L,
			"ROBOT-01",
			"RETURN_HOME",
			taskStatus,
			currentStep,
			progressPercent,
			message,
			errorCode,
			null,
			"SUCCESS",
			retryCount,
			null,
			null,
			null,
			null,
			null,
			"ctrl-home",
			null,
			null,
			"execute",
			null,
			null
		);
	}

	private boolean hasWebSocketPublishedState(ControlPcTaskEventProcessor processor, Long missionId) {
		return missionWebSocketPublishGate(processor).hasPublishedState(missionId);
	}

	private List<TransactionSynchronization> processWithSynchronization(
		ControlPcTaskEventProcessor processor,
		ControlPcTaskEvent event
	) {
		return runWithSynchronization(() -> processor.process(event));
	}

	private List<TransactionSynchronization> runWithSynchronization(Runnable action) {
		TransactionSynchronizationManager.initSynchronization();
		try {
			action.run();
			return List.copyOf(TransactionSynchronizationManager.getSynchronizations());
		} finally {
			TransactionSynchronizationManager.clearSynchronization();
		}
	}

	private MissionWebSocketPublishGate missionWebSocketPublishGate(ControlPcTaskEventProcessor processor) {
		return (MissionWebSocketPublishGate)getField(processor, "missionWebSocketPublishGate");
	}

	private void putLastWebSocketPublishedAt(
		ControlPcTaskEventProcessor processor,
		Long missionId,
		OffsetDateTime publishedAt
	) {
		missionWebSocketPublishGate(processor).putLastPublishedAt(missionId, publishedAt);
	}

	private void putTerminalPublishedMarker(
		ControlPcTaskEventProcessor processor,
		String taskStatus,
		String errorCode
	) {
		missionWebSocketPublishGate(processor).markPublished(
			5001L,
			progressEvent(5001L, "ROBOT-01", taskStatus, taskStatus.toLowerCase(), 100, "terminal", errorCode, 0),
			OffsetDateTime.now()
		);
	}
}
