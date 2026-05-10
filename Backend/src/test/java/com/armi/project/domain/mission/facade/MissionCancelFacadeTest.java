package com.armi.project.domain.mission.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doThrow;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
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

import com.armi.project.common.exception.BusinessException;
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
import com.armi.project.common.websocket.publisher.StaffNurseCallWebSocketPublisher;
import com.armi.project.common.websocket.publisher.StaffInquiryWebSocketPublisher;
import com.armi.project.common.websocket.publisher.TabletWebSocketPublisher;
import com.armi.project.common.websocket.publisher.NurseCallWebSocketPublisher;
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
import com.armi.project.domain.mission.exception.MissionErrorCode;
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
	private MissionStateConverter missionStateConverter;

	@Mock
	private ObjectProvider<RealtimePublisher> realtimePublisherProvider;

	@Mock
	private ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;

	@Mock
	private MissionRuntimeStateStore missionRuntimeStateStore;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

	@Mock
	private RobotRuntimeStateStore robotRuntimeStateStore;

	@Mock
	private RealtimePublisher realtimePublisher;

	@Test
	@DisplayName("진행 중인 미션을 취소하고 상태 전이와 이벤트를 처리한다")
	void cancel_success() {
		MissionCancelFacade facade = createFacade();
		Mission mission = createMission(MissionStatus.READY);
		Mission canceledMission = createMission(MissionStatus.CANCELED);
		setField(canceledMission, "failReason", CANCEL_REASON);
		Session session = createSession();

		when(missionService.getMission(MISSION_ID)).thenReturn(mission);
		when(sessionRepository.findById(SESSION_ID)).thenReturn(Optional.of(session));
		when(missionService.cancelMission(MISSION_ID, CANCEL_REASON)).thenReturn(canceledMission);
		when(realtimePublisherProvider.getIfAvailable()).thenReturn(realtimePublisher);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(MISSION_ID)).thenReturn(Optional.of(new MissionRuntimeState(
			MISSION_ID, REQUEST_ID, SESSION_ID, 101L, TABLET_ID, 12L,
			null, Intent.DELIVER_OBJECT, MissionStatus.READY,
			null, null, null, null, null,
			RobotTaskStatus.DETECTING, null, null, null, null,
			OffsetDateTime.now()
		)));
		when(missionStateConverter.toCancelResponse(any(), any(), any(), any()))
			.thenReturn(new CancelMissionResponse(MISSION_ID, REQUEST_ID, SESSION_ID, TABLET_ID, MissionStatus.READY.name(), MissionStatus.CANCELED.name(), OffsetDateTime.now()));

		CancelMissionResponse response = facade.cancel(MISSION_ID, new CancelMissionRequest(CANCEL_REASON), createTabletPrincipal());

		assertThat(response.missionId()).isEqualTo(MISSION_ID);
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
		WebSocketEventPublisher eventPublisher = new WebSocketEventPublisher(messagingTemplate, flattener);
		RealtimePublisher realtimePublisher = new WebSocketRealtimePublisher(
			new MissionWebSocketPublisher(eventPublisher),
			new TabletWebSocketPublisher(eventPublisher),
			new NurseCallWebSocketPublisher(eventPublisher),
			new StaffNurseCallWebSocketPublisher(eventPublisher),
			new StaffInquiryWebSocketPublisher(eventPublisher),
			eventPublisher
		);
		MissionCancelFacade facade = createFacade();

		when(missionService.getMission(MISSION_ID)).thenReturn(mission);
		when(sessionRepository.findById(SESSION_ID)).thenReturn(Optional.of(session));
		when(missionService.cancelMission(MISSION_ID, CANCEL_REASON)).thenReturn(canceledMission);
		when(realtimePublisherProvider.getIfAvailable()).thenReturn(realtimePublisher);

		facade.cancel(MISSION_ID, new CancelMissionRequest(CANCEL_REASON), createTabletPrincipal());

		ArgumentCaptor<Map<String, Object>> payloadCaptor = ArgumentCaptor.forClass(Map.class);
		verify(messagingTemplate, times(2)).convertAndSend(anyString(), payloadCaptor.capture());
		assertThat(payloadCaptor.getAllValues()).anySatisfy(payload -> {
			assertThat(payload.get("type")).isEqualTo("MISSION_CANCELED");
			assertThat(payload.get("missionId")).isEqualTo(MISSION_ID);
			assertThat(payload.get("missionStatus")).isEqualTo("CANCELED");
			assertThat(payload.get("cancelReason")).isEqualTo(CANCEL_REASON);
		});
	}

	@Test
	@DisplayName("이미 종료된 미션이면 상태를 변경하지 않고 종료 정보를 반환한다")
	void cancel_alreadyCanceled_returnsCurrentStatus() {
		MissionCancelFacade facade = createFacade();
		Mission mission = createMission(MissionStatus.CANCELED);

		when(missionService.getMission(MISSION_ID)).thenReturn(mission);

		assertThatThrownBy(() -> facade.cancel(MISSION_ID, new CancelMissionRequest(CANCEL_REASON), createTabletPrincipal()))
			.isInstanceOf(BusinessException.class)
			.hasFieldOrPropertyWithValue("errorCode", MissionErrorCode.MISSION_ALREADY_FINISHED);

		verify(missionService, times(0)).cancelMission(anyLong(), anyString());
	}

	@Test
	@DisplayName("취소 처리 중 런타임 업데이트 실패는 무시하고 핵심 로직을 완수한다")
	void cancel_runtimeUpdateFailure_ignoresException() {
		MissionCancelFacade facade = createFacade();
		Mission mission = createMission(MissionStatus.READY);
		Mission canceledMission = createMission(MissionStatus.CANCELED);
		setField(canceledMission, "failReason", CANCEL_REASON);
		Session session = createSession();

		when(missionService.getMission(MISSION_ID)).thenReturn(mission);
		when(sessionRepository.findById(SESSION_ID)).thenReturn(Optional.of(session));
		when(missionService.cancelMission(MISSION_ID, CANCEL_REASON)).thenReturn(canceledMission);
		when(realtimePublisherProvider.getIfAvailable()).thenReturn(realtimePublisher);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionStateConverter.toCancelResponse(any(), any(), any(), any()))
			.thenReturn(new CancelMissionResponse(MISSION_ID, REQUEST_ID, SESSION_ID, TABLET_ID, MissionStatus.READY.name(), MissionStatus.CANCELED.name(), OffsetDateTime.now()));
		doThrow(new RuntimeException("redis down")).when(missionRuntimeStateStore).update(any(UpdateMissionRuntimeStateCommand.class));

		CancelMissionResponse response = facade.cancel(MISSION_ID, new CancelMissionRequest(CANCEL_REASON), createTabletPrincipal());

		assertThat(response.missionStatus()).isEqualTo(MissionStatus.CANCELED.name());
	}

	private MissionCancelFacade createFacade() {
		return new MissionCancelFacade(
			missionService,
			sessionRepository,
			missionStateConverter,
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
			InputType.TOUCH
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
