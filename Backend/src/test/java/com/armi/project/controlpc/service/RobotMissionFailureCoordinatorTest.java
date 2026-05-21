package com.armi.project.controlpc.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anySet;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;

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
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.robotactionlog.entity.RobotActionLog;
import com.armi.project.domain.robotactionlog.entity.RobotActionType;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;
import com.armi.project.domain.robotactionlog.repository.RobotActionLogRepository;

@ExtendWith(MockitoExtension.class)
class RobotMissionFailureCoordinatorTest {

	@Mock
	private MissionRepository missionRepository;

	@Mock
	private RobotActionLogRepository robotActionLogRepository;

	@Mock
	private ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private MissionRuntimeStateStore missionRuntimeStateStore;

	@Mock
	private RobotRuntimeStateStore robotRuntimeStateStore;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

	@Mock
	private MissionWebSocketPublisher missionWebSocketPublisher;

	@Mock
	private TabletWebSocketPublisher tabletWebSocketPublisher;

	@Mock
	private StaffRobotWebSocketPublisher staffRobotWebSocketPublisher;

	@Mock
	private RobotMissionFailureLogGate logGate;

	private RobotMissionFailureCoordinator coordinator;

	@BeforeEach
	void setUp() {
		lenient().when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		lenient().when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		lenient().when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		lenient().when(missionWebSocketPublisher.publishMissionFailed(anyLong(), any(MissionFailedEventPayload.class)))
			.thenReturn(true);
		lenient().when(tabletWebSocketPublisher.missionFailed(any(String.class), any(MissionFailedEventPayload.class)))
			.thenReturn(true);
		lenient().when(staffRobotWebSocketPublisher.publishStatusChanged(any(StaffRobotStatusEventPayload.class)))
			.thenReturn(true);
		lenient().when(logGate.shouldLogNoActiveMissionForHwError(any(String.class), any(String.class), anyLong()))
			.thenReturn(true);
		lenient().when(logGate.shouldLogSideEffectFailure(any(String.class), any(String.class), anyLong()))
			.thenReturn(true);
		lenient().when(logGate.shouldLogWebSocketFailure(any(String.class), any(Long.class), any(String.class), anyLong()))
			.thenReturn(true);
		lenient().when(logGate.shouldLogDbTransitionFailure(any(Long.class), any(String.class), anyLong()))
			.thenReturn(true);
		coordinator = new RobotMissionFailureCoordinator(
			missionRepository,
			robotActionLogRepository,
			missionRuntimeStateStoreProvider,
			robotRuntimeStateStoreProvider,
			tabletRuntimeStateStoreProvider,
			missionWebSocketPublisher,
			tabletWebSocketPublisher,
			staffRobotWebSocketPublisher,
			new MissionWebSocketPublishGate(),
			logGate
		);
	}

	@Test
	@DisplayName("missionless HW_ERROR는 robotId의 활성 ROBOT_ACTION 미션만 FAILED 처리하고 runtime/WebSocket을 갱신한다")
	void failActiveRobotMissionByHwError_failsActiveRobotMissionOnly() {
		Mission mission = mission(5001L, MissionStatus.IN_PROGRESS, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT);
		when(robotRuntimeStateStore.findByRobotId("ROB-001")).thenReturn(Optional.of(robotRuntime("ROB-001", 5001L)));
		when(missionRepository.findById(5001L)).thenReturn(Optional.of(mission));
		when(missionRepository.failActiveRobotMission(
			eq(5001L), eq(TaskType.ROBOT_ACTION), anySet(), anySet(), eq(MissionStatus.FAILED),
			eq(RobotMissionFailureCoordinator.HW_ERROR_FAIL_REASON), any(OffsetDateTime.class)
		)).thenReturn(1);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntime()));
		when(tabletRuntimeStateStore.findByTabletId("TAB-01")).thenReturn(Optional.of(tabletRuntime(5001L)));

		RobotMissionFailureResult result =
			coordinator.failActiveRobotMissionByHwError("ROB-001", hwErrorEvent());

		assertThat(result.transitionApplied()).isTrue();
		ArgumentCaptor<UpdateRobotRuntimeStateCommand> robotCaptor =
			ArgumentCaptor.forClass(UpdateRobotRuntimeStateCommand.class);
		verify(robotRuntimeStateStore).update(robotCaptor.capture());
		assertThat(robotCaptor.getValue().robotStatus()).isEqualTo(RobotRuntimeStatus.ERROR);
		assertThat(robotCaptor.getValue().lastTaskStatus()).isEqualTo(RobotTaskStatus.HW_ERROR);
		assertThat(robotCaptor.getValue().lastErrorCode()).isEqualTo("DIAGNOSTICS_TIMEOUT");
		verify(missionWebSocketPublisher).publishMissionFailed(eq(5001L), any(MissionFailedEventPayload.class));
		verify(tabletWebSocketPublisher).missionFailed(eq("TAB-01"), any(MissionFailedEventPayload.class));
		verify(staffRobotWebSocketPublisher).publishStatusChanged(any(StaffRobotStatusEventPayload.class));
	}

	@Test
	@DisplayName("Redis mission_state 갱신 실패는 WebSocket 발행을 막지 않는다")
	void failActiveRobotMissionByHwError_whenMissionRuntimeFails_stillPublishesWebSocket() {
		Mission mission = mission(5001L, MissionStatus.IN_PROGRESS, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT);
		when(robotRuntimeStateStore.findByRobotId("ROB-001")).thenReturn(Optional.of(robotRuntime("ROB-001", 5001L)));
		when(missionRepository.findById(5001L)).thenReturn(Optional.of(mission));
		when(missionRepository.failActiveRobotMission(
			eq(5001L), eq(TaskType.ROBOT_ACTION), anySet(), anySet(), eq(MissionStatus.FAILED),
			eq(RobotMissionFailureCoordinator.HW_ERROR_FAIL_REASON), any(OffsetDateTime.class)
		)).thenReturn(1);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntime()));
		when(tabletRuntimeStateStore.findByTabletId("TAB-01")).thenReturn(Optional.of(tabletRuntime(5001L)));
		doThrow(new IllegalStateException("redis down"))
			.when(missionRuntimeStateStore).update(any(UpdateMissionRuntimeStateCommand.class));

		RobotMissionFailureResult result =
			coordinator.failActiveRobotMissionByHwError("ROB-001", hwErrorEvent());

		assertThat(result.sideEffectResults().missionRuntimeUpdated()).isFalse();
		verify(missionWebSocketPublisher).publishMissionFailed(eq(5001L), any(MissionFailedEventPayload.class));
		verify(tabletWebSocketPublisher).missionFailed(eq("TAB-01"), any(MissionFailedEventPayload.class));
	}

	@Test
	@DisplayName("DB 조건부 update가 0건이면 이미 처리된 것으로 보고 side-effect를 실행하지 않는다")
	void failActiveRobotMissionByHwError_whenConditionalUpdateNoOps_skipsSideEffects() {
		Mission mission = mission(5001L, MissionStatus.IN_PROGRESS, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT);
		when(robotRuntimeStateStore.findByRobotId("ROB-001")).thenReturn(Optional.of(robotRuntime("ROB-001", 5001L)));
		when(missionRepository.findById(5001L)).thenReturn(Optional.of(mission));
		when(missionRepository.failActiveRobotMission(
			eq(5001L), eq(TaskType.ROBOT_ACTION), anySet(), anySet(), eq(MissionStatus.FAILED),
			eq(RobotMissionFailureCoordinator.HW_ERROR_FAIL_REASON), any(OffsetDateTime.class)
		)).thenReturn(0);

		RobotMissionFailureResult result =
			coordinator.failActiveRobotMissionByHwError("ROB-001", hwErrorEvent());

		assertThat(result.transitionApplied()).isFalse();
		verify(missionRuntimeStateStore, never()).update(any(UpdateMissionRuntimeStateCommand.class));
		verify(missionWebSocketPublisher, never()).publishMissionFailed(anyLong(), any(MissionFailedEventPayload.class));
	}

	@Test
	@DisplayName("timeout 실패는 RobotActionLog의 robotId를 사용해 FAILED side-effect를 실행한다")
	void failTimedOutMission_usesRobotActionLogRobotId() {
		Mission mission = mission(5001L, MissionStatus.IN_PROGRESS, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT);
		when(robotActionLogRepository.findTopByMissionIdAndRobotIdIsNotNullOrderByCreatedAtDesc(5001L))
			.thenReturn(Optional.of(RobotActionLog.create(5001L, "ROB-001", RobotActionType.PICK_AND_PLACE)));
		when(missionRepository.failActiveRobotMission(
			eq(5001L), eq(TaskType.ROBOT_ACTION), anySet(), anySet(), eq(MissionStatus.FAILED),
			eq(RobotMissionFailureCoordinator.TIMEOUT_FAIL_REASON), any(OffsetDateTime.class)
		)).thenReturn(1);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(missionRuntime()));
		when(tabletRuntimeStateStore.findByTabletId("TAB-01")).thenReturn(Optional.of(tabletRuntime(5001L)));

		RobotMissionFailureResult result = coordinator.failTimedOutMission(mission, OffsetDateTime.now());

		assertThat(result.transitionApplied()).isTrue();
		ArgumentCaptor<UpdateMissionRuntimeStateCommand> missionCaptor =
			ArgumentCaptor.forClass(UpdateMissionRuntimeStateCommand.class);
		verify(missionRuntimeStateStore).update(missionCaptor.capture());
		assertThat(missionCaptor.getValue().missionStatus()).isEqualTo(MissionStatus.FAILED);
		assertThat(missionCaptor.getValue().taskStatus()).isEqualTo(RobotTaskStatus.FAILED);
		assertThat(missionCaptor.getValue().errorCode()).isEqualTo(RobotMissionFailureCoordinator.TIMEOUT_ERROR_CODE);
		verify(tabletRuntimeStateStore).update(any(UpdateTabletRuntimeStateCommand.class));
	}

	private Mission mission(Long missionId, MissionStatus status, TaskType taskType, Intent intent) {
		Mission mission = Mission.create(7001L, 3001L, taskType, intent, InputType.VOICE);
		setField(mission, "missionId", missionId);
		setField(mission, "missionStatus", status);
		return mission;
	}

	private ControlPcTaskEvent hwErrorEvent() {
		return new ControlPcTaskEvent(
			null,
			"ROB-001",
			null,
			"HW_ERROR",
			"health_monitor",
			0,
			null,
			"DIAGNOSTICS_TIMEOUT",
			null,
			null,
			0,
			1779031838034L,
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

	private RobotRuntimeState robotRuntime(String robotId, Long missionId) {
		return new RobotRuntimeState(robotId, RobotRuntimeStatus.EXECUTING, missionId, RobotTaskStatus.EXECUTING,
			null, OffsetDateTime.now());
	}

	private MissionRuntimeState missionRuntime() {
		return new MissionRuntimeState(
			5001L,
			7001L,
			3001L,
			9001L,
			"TAB-01",
			8001L,
			"ROB-001",
			Intent.DELIVER_OBJECT,
			MissionStatus.IN_PROGRESS,
			null,
			"moving",
			20,
			30,
			null,
			RobotTaskStatus.EXECUTING,
			null,
			null,
			0,
			null,
			OffsetDateTime.now()
		);
	}

	private TabletRuntimeState tabletRuntime(Long missionId) {
		return new TabletRuntimeState("TAB-01", 9001L, 8001L, "ROB-001", 3001L, missionId, null, true, true, false,
			OffsetDateTime.now());
	}
}
