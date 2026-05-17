package com.armi.project.controlpc.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

import java.time.OffsetDateTime;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.controlpc.dto.ControlRequestMapEntry;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;

@ExtendWith(MockitoExtension.class)
class ControlPcRuntimeUpdaterTest {

	@Mock
	private ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private RobotRuntimeStateStore robotRuntimeStateStore;

	@Test
	void planNormal_createsMissionAndRobotWriteDecisions() {
		ControlPcRuntimeUpdater updater = createUpdater();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());

		NormalRuntimeUpdatePlan plan = updater.planNormal(
			event("EXECUTING", 10, null),
			context(null),
			OffsetDateTime.now()
		);

		assertThat(plan.mission().write()).isTrue();
		assertThat(plan.mission().command()).isInstanceOf(UpdateMissionRuntimeStateCommand.class);
		assertThat(plan.robot().write()).isTrue();
		assertThat(plan.robot().command()).isInstanceOf(UpdateRobotRuntimeStateCommand.class);
	}

	@Test
	void planNormal_skipsDuplicateMissionRuntime() {
		ControlPcRuntimeUpdater updater = createUpdater();
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.empty());

		NormalRuntimeUpdatePlan plan = updater.planNormal(
			event("EXECUTING", 10, null),
			context(runtimeState(10, RobotTaskStatus.EXECUTING, OffsetDateTime.now())),
			OffsetDateTime.now()
		);

		assertThat(plan.mission().write()).isFalse();
		assertThat(plan.mission().reason()).isEqualTo(RuntimeSkipReason.THROTTLED);
	}

	@Test
	void planTerminal_preservesRobotDisconnectedOfflineDecision() {
		ControlPcRuntimeUpdater updater = createUpdater();

		TerminalRuntimeUpdatePlan plan = updater.planTerminal(
			event("FAILED", 100, ControlPcTaskEventProcessor.ROBOT_DISCONNECTED_ERROR_CODE),
			context(runtimeState(10, RobotTaskStatus.EXECUTING, OffsetDateTime.now())),
			OffsetDateTime.now()
		);

		assertThat(plan.mission().write()).isTrue();
		assertThat(plan.robot().write()).isTrue();
		UpdateRobotRuntimeStateCommand robotCommand = (UpdateRobotRuntimeStateCommand)plan.robot().command();
		assertThat(robotCommand.robotStatus()).isEqualTo(RobotRuntimeStatus.OFFLINE);
		assertThat(plan.tablet().write()).isFalse();
		assertThat(plan.tablet().reason()).isEqualTo(RuntimeSkipReason.STORE_UNAVAILABLE);
	}

	private ControlPcRuntimeUpdater createUpdater() {
		return new ControlPcRuntimeUpdater(robotRuntimeStateStoreProvider, tabletRuntimeStateStoreProvider);
	}

	private ControlPcMissionResolutionResult context(MissionRuntimeState runtimeState) {
		ControlRequestMapEntry mapEntry = new ControlRequestMapEntry(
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
		return new ControlPcMissionResolutionResult(
			5001L,
			"ctrl-1",
			"ROBOT-01",
			7001L,
			3001L,
			"TAB-05",
			101L,
			12L,
			mapEntry,
			runtimeState,
			MissionResolutionSource.EVENT_MISSION_ID
		);
	}

	private MissionRuntimeState runtimeState(Integer progress, RobotTaskStatus taskStatus, OffsetDateTime updatedAt) {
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
			"grasp",
			progress,
			null,
			null,
			taskStatus,
			"message",
			null,
			0,
			"message",
			updatedAt
		);
	}

	private ControlPcTaskEvent event(String taskStatus, Integer progress, String errorCode) {
		return new ControlPcTaskEvent(
			5001L,
			"ROBOT-01",
			"PICK_AND_DELIVER",
			taskStatus,
			"grasp",
			progress,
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
