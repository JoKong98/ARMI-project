package com.armi.project.domain.mission.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doThrow;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.Map;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.messaging.simp.SimpMessagingTemplate;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
import com.armi.project.common.websocket.publisher.TabletWebSocketPublisher;
import com.armi.project.common.websocket.publisher.WebSocketEventPublisher;
import com.armi.project.common.websocket.publisher.WebSocketPayloadFlattener;
import com.armi.project.domain.mission.converter.MissionStateConverter;
import com.armi.project.domain.mission.dto.request.CancelMissionRequest;
import com.armi.project.domain.mission.dto.response.CancelMissionResponse;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.repository.SessionRepository;
import com.armi.project.realtime.event.MissionEvent;
import com.armi.project.realtime.publisher.RealtimePublisher;
import com.armi.project.realtime.publisher.WebSocketRealtimePublisher;
import com.fasterxml.jackson.databind.ObjectMapper;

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
	private ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<RealtimePublisher> realtimePublisherProvider;

	@Mock
	private RealtimePublisher realtimePublisher;

	@Mock
	private MissionRuntimeStateStore missionRuntimeStateStore;

	@Mock
	private RobotRuntimeStateStore robotRuntimeStateStore;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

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
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(MISSION_ID)).thenReturn(Optional.of(new MissionRuntimeState(
			MISSION_ID,
			REQUEST_ID,
			SESSION_ID,
			101L,
			TABLET_ID,
			12L,
			"ROBOT-01",
			Intent.DELIVER_OBJECT,
			MissionStatus.IN_PROGRESS,
			null,
			null,
			null,
			null,
			null,
			RobotTaskStatus.EXECUTING,
			null,
			null,
			null,
			null,
			null
		)));
		when(realtimePublisherProvider.getIfAvailable()).thenReturn(realtimePublisher);

		CancelMissionResponse response = facade.cancel(MISSION_ID, new CancelMissionRequest(CANCEL_REASON), createTabletPrincipal());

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
		ArgumentCaptor<UpdateRobotRuntimeStateCommand> runtimeCaptor =
			ArgumentCaptor.forClass(UpdateRobotRuntimeStateCommand.class);
		verify(robotRuntimeStateStore).update(runtimeCaptor.capture());
		assertThat(runtimeCaptor.getValue().robotId()).isEqualTo("ROBOT-01");
		assertThat(runtimeCaptor.getValue().robotStatus()).isEqualTo(RobotRuntimeStatus.STOPPED);
		assertThat(runtimeCaptor.getValue().currentMissionId()).isEqualTo(MISSION_ID);
		assertThat(runtimeCaptor.getValue().lastTaskStatus()).isEqualTo(RobotTaskStatus.CANCELED);
		assertThat(runtimeCaptor.getValue().lastErrorCode()).isNull();
		ArgumentCaptor<UpdateMissionRuntimeStateCommand> missionRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateMissionRuntimeStateCommand.class);
		verify(missionRuntimeStateStore).update(missionRuntimeCaptor.capture());
		assertThat(missionRuntimeCaptor.getValue().missionStatus()).isEqualTo(MissionStatus.CANCELED);
		assertThat(missionRuntimeCaptor.getValue().failReason()).isEqualTo(CANCEL_REASON);
		ArgumentCaptor<UpdateTabletRuntimeStateCommand> tabletRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateTabletRuntimeStateCommand.class);
		verify(tabletRuntimeStateStore).update(tabletRuntimeCaptor.capture());
		assertThat(tabletRuntimeCaptor.getValue().tabletId()).isEqualTo(TABLET_ID);
		assertThat(tabletRuntimeCaptor.getValue().sessionId()).isEqualTo(SESSION_ID);
		assertThat(tabletRuntimeCaptor.getValue().missionId()).isNull();
		assertThat(tabletRuntimeCaptor.getValue().hasActiveSession()).isTrue();
		assertThat(tabletRuntimeCaptor.getValue().hasActiveMission()).isFalse();
	}

	@Test
	@DisplayName("Redis runtime update failure does not break mission cancellation")
	void cancel_runtimeUpdateFailure_doesNotBreakCancellation() {
		Mission mission = createMission(MissionStatus.READY);
		Mission canceledMission = createMission(MissionStatus.CANCELED);
		setField(canceledMission, "failReason", CANCEL_REASON);
		Session session = createSession();
		MissionCancelFacade facade = createFacade();

		when(missionService.getMission(MISSION_ID)).thenReturn(mission);
		when(sessionRepository.findById(SESSION_ID)).thenReturn(Optional.of(session));
		when(missionService.cancelMission(MISSION_ID, CANCEL_REASON)).thenReturn(canceledMission);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		doThrow(new RuntimeException("redis down"))
			.when(missionRuntimeStateStore)
			.update(any(UpdateMissionRuntimeStateCommand.class));
		when(realtimePublisherProvider.getIfAvailable()).thenReturn(realtimePublisher);

		CancelMissionResponse response = facade.cancel(MISSION_ID, new CancelMissionRequest(CANCEL_REASON), createTabletPrincipal());

		assertThat(response.missionStatus()).isEqualTo(MissionStatus.CANCELED.name());
		verify(realtimePublisher, times(1)).publishToMission(eq(MISSION_ID), org.mockito.ArgumentMatchers.any(MissionEvent.class));
	}

	@Test
	@DisplayName("mission cancel keeps mission/tablet publish path and external payload is flat")
	void cancel_success_publishesFlatPayloadExternally() {
		Mission mission = createMission(MissionStatus.READY);
		Mission canceledMission = createMission(MissionStatus.CANCELED);
		setField(canceledMission, "failReason", CANCEL_REASON);
		Session session = createSession();
		SimpMessagingTemplate messagingTemplate = org.mockito.Mockito.mock(SimpMessagingTemplate.class);
		WebSocketPayloadFlattener flattener =
			new WebSocketPayloadFlattener(new ObjectMapper().findAndRegisterModules());
		RealtimePublisher realtimePublisher = new WebSocketRealtimePublisher(
			new MissionWebSocketPublisher(new WebSocketEventPublisher(messagingTemplate, flattener)),
			new TabletWebSocketPublisher(new WebSocketEventPublisher(messagingTemplate, flattener))
		);
		MissionCancelFacade facade = createFacade();

		when(missionService.getMission(MISSION_ID)).thenReturn(mission);
		when(sessionRepository.findById(SESSION_ID)).thenReturn(Optional.of(session));
		when(missionService.cancelMission(MISSION_ID, CANCEL_REASON)).thenReturn(canceledMission);
		when(realtimePublisherProvider.getIfAvailable()).thenReturn(realtimePublisher);

		facade.cancel(MISSION_ID, new CancelMissionRequest(CANCEL_REASON), createTabletPrincipal());

		ArgumentCaptor<Map<String, Object>> payloadCaptor = ArgumentCaptor.forClass(Map.class);
		verify(messagingTemplate, times(2)).convertAndSend(anyString(), payloadCaptor.capture());
		assertThat(payloadCaptor.getAllValues())
			.allSatisfy(payload -> assertThat(payload)
				.containsEntry("type", "MISSION_CANCELED")
				.containsEntry("missionId", MISSION_ID)
				.containsEntry("missionStatus", "CANCELED")
				.containsEntry("message", "미션이 취소되었습니다.")
				.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt"));
	}

	private MissionCancelFacade createFacade() {
		return new MissionCancelFacade(
			missionService,
			sessionRepository,
			new MissionStateConverter(),
			missionRuntimeStateStoreProvider,
			robotRuntimeStateStoreProvider,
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
