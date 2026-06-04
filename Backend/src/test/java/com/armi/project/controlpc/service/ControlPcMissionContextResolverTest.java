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
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.controlpc.dto.ControlRequestMapEntry;
import com.armi.project.controlpc.store.ControlRequestMapStore;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;

@ExtendWith(MockitoExtension.class)
class ControlPcMissionContextResolverTest {

	@Mock
	private ObjectProvider<ControlRequestMapStore> controlRequestMapStoreProvider;

	@Mock
	private ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	@Mock
	private ControlRequestMapStore controlRequestMapStore;

	@Mock
	private MissionRuntimeStateStore missionRuntimeStateStore;

	@Test
	void resolve_withControlRequestMap_resolvesMissionContext() {
		ControlPcMissionContextResolver resolver = createResolver();
		when(controlRequestMapStoreProvider.getIfAvailable()).thenReturn(controlRequestMapStore);
		when(controlRequestMapStore.findByControlRequestId("ctrl-1")).thenReturn(Optional.of(mapEntry()));
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.empty());

		ControlPcMissionResolutionResult result = resolver.resolve(event(null, null, "ctrl-1"));

		assertThat(result.missionResolved()).isTrue();
		assertThat(result.source()).isEqualTo(MissionResolutionSource.CONTROL_REQUEST_MAP);
		assertThat(result.missionId()).isEqualTo(5001L);
		assertThat(result.tabletId()).isEqualTo("TAB-05");
		assertThat(result.robotId()).isEqualTo("ROBOT-01");
	}

	@Test
	void resolve_withEventMissionId_usesEventMissionIdAndRuntimeFallback() {
		ControlPcMissionContextResolver resolver = createResolver();
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(runtimeState()));

		ControlPcMissionResolutionResult result = resolver.resolve(event(5001L, null, "ctrl-1"));

		assertThat(result.source()).isEqualTo(MissionResolutionSource.EVENT_MISSION_ID);
		assertThat(result.tabletId()).isEqualTo("TAB-RUNTIME");
		assertThat(result.sessionId()).isEqualTo(3002L);
		assertThat(result.robotId()).isEqualTo("ROBOT-RUNTIME");
	}

	@Test
	void resolve_withoutMissionContext_returnsUnresolvedResult() {
		ControlPcMissionContextResolver resolver = createResolver();

		ControlPcMissionResolutionResult result = resolver.resolve(event(null, null, null));

		assertThat(result.missionResolved()).isFalse();
		assertThat(result.source()).isEqualTo(MissionResolutionSource.BLANK_CONTROL_REQUEST_ID);
	}

	private ControlPcMissionContextResolver createResolver() {
		return new ControlPcMissionContextResolver(controlRequestMapStoreProvider, missionRuntimeStateStoreProvider);
	}

	private ControlRequestMapEntry mapEntry() {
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

	private MissionRuntimeState runtimeState() {
		return new MissionRuntimeState(
			5001L,
			7002L,
			3002L,
			102L,
			"TAB-RUNTIME",
			13L,
			"ROBOT-RUNTIME",
			Intent.DELIVER_OBJECT,
			MissionStatus.IN_PROGRESS,
			null,
			"grasp",
			10,
			null,
			null,
			RobotTaskStatus.EXECUTING,
			"message",
			null,
			0,
			null,
			OffsetDateTime.now()
		);
	}

	private ControlPcTaskEvent event(Long missionId, String robotId, String controlRequestId) {
		return new ControlPcTaskEvent(
			missionId,
			robotId,
			"PICK_AND_DELIVER",
			"EXECUTING",
			"grasp",
			10,
			"message",
			null,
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
}
