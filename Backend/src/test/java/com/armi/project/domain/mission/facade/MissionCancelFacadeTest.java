package com.armi.project.domain.mission.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;

import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.mission.converter.MissionStateConverter;
import com.armi.project.domain.mission.dto.request.CancelMissionRequest;
import com.armi.project.domain.mission.dto.response.CancelMissionResponse;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.repository.SessionRepository;
import com.armi.project.realtime.event.MissionEvent;
import com.armi.project.realtime.publisher.RealtimePublisher;

@ExtendWith(MockitoExtension.class)
class MissionCancelFacadeTest {

	private static final Long MISSION_ID = 5001L;
	private static final Long REQUEST_ID = 7001L;
	private static final Long SESSION_ID = 3001L;
	private static final String TABLET_ID = "TAB-05";
	private static final String CANCEL_REASON = "user cancel";

	@Mock
	private MissionService missionService;

	@Mock
	private SessionRepository sessionRepository;

	@Mock
	private ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<RealtimePublisher> realtimePublisherProvider;

	@Mock
	private RealtimePublisher realtimePublisher;

	@Test
	@DisplayName("mission cancel publishes MISSION_CANCELED realtime event")
	void cancel_success_publishesMissionCanceledEvent() {
		Mission mission = createMission(MissionStatus.READY);
		Mission canceledMission = createMission(MissionStatus.CANCELED);
		setField(canceledMission, "failReason", CANCEL_REASON);
		Session session = createSession();
		MissionCancelFacade facade = createFacade();

		when(missionService.getMission(MISSION_ID)).thenReturn(mission);
		when(sessionRepository.findById(SESSION_ID)).thenReturn(Optional.of(session));
		when(missionService.cancelMission(MISSION_ID, CANCEL_REASON)).thenReturn(canceledMission);
		when(realtimePublisherProvider.getIfAvailable()).thenReturn(realtimePublisher);

		CancelMissionResponse response = facade.cancel(
			MISSION_ID,
			new CancelMissionRequest(CANCEL_REASON),
			createTabletPrincipal()
		);

		ArgumentCaptor<MissionEvent> eventCaptor = ArgumentCaptor.forClass(MissionEvent.class);
		verify(realtimePublisher).publishToMission(eq(MISSION_ID), eventCaptor.capture());
		MissionEvent event = eventCaptor.getValue();
		assertThat(event.eventType()).isEqualTo(WebSocketEventType.MISSION_CANCELED.name());
		assertThat(event.missionId()).isEqualTo(MISSION_ID);
		assertThat(event.requestId()).isEqualTo(REQUEST_ID);
		assertThat(event.sessionId()).isEqualTo(SESSION_ID);
		assertThat(event.tabletId()).isEqualTo(TABLET_ID);
		assertThat(event.missionStatus()).isEqualTo(MissionStatus.CANCELED.name());
		assertThat(event.cancelReason()).isEqualTo(CANCEL_REASON);
		assertThat(response.missionStatus()).isEqualTo(MissionStatus.CANCELED.name());
	}

	private MissionCancelFacade createFacade() {
		return new MissionCancelFacade(
			missionService,
			sessionRepository,
			new MissionStateConverter(),
			missionRuntimeStateStoreProvider,
			tabletRuntimeStateStoreProvider,
			realtimePublisherProvider
		);
	}

	private Mission createMission(MissionStatus missionStatus) {
		Mission mission = Mission.create(
			REQUEST_ID,
			SESSION_ID,
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			InputType.VOICE
		);
		setField(mission, "missionId", MISSION_ID);
		setField(mission, "missionStatus", missionStatus);
		return mission;
	}

	private Session createSession() {
		Session session = Session.create(101L, TABLET_ID, 12L);
		setField(session, "sessionId", SESSION_ID);
		return session;
	}

	private JwtAuthenticationPrincipal createTabletPrincipal() {
		return new JwtAuthenticationPrincipal(TABLET_ID, TokenType.TABLET, TABLET_ID, 101L, 12L, null, null, null, null);
	}
}
