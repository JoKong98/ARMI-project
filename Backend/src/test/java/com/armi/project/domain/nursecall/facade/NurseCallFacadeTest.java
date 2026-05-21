package com.armi.project.domain.nursecall.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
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
import org.springframework.context.ApplicationEventPublisher;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.runtime.model.UpdateNurseCallRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.NurseCallRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.converter.NurseCallConverter;
import com.armi.project.domain.nursecall.dto.request.CreateNurseCallRequest;
import com.armi.project.domain.nursecall.dto.response.CreateNurseCallResponse;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.nursecall.exception.NurseCallErrorCode;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.patient.service.PatientService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.service.RequestService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.tablet.service.TabletService;
import com.armi.project.realtime.event.NurseCallEvent;
import com.armi.project.realtime.event.spring.NurseCallCreatedSpringEvent;

@ExtendWith(MockitoExtension.class)
class NurseCallFacadeTest {

	@Mock
	private TabletService tabletService;

	@Mock
	private BedStationService bedStationService;

	@Mock
	private PatientService patientService;

	@Mock
	private SessionService sessionService;

	@Mock
	private RequestService requestService;

	@Mock
	private MissionService missionService;

	@Mock
	private NurseCallService nurseCallService;

	@Mock
	private ChatMessageService chatMessageService;

	@Mock
	private ApplicationEventPublisher eventPublisher;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<NurseCallRuntimeStateStore> nurseCallRuntimeStateStoreProvider;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

	@Mock
	private NurseCallRuntimeStateStore nurseCallRuntimeStateStore;

	@Test
	@DisplayName("missionId가 없으면 요청과 미션을 생성하고 간호사 호출 생성 이벤트를 발행한다")
	void createNurseCall_withoutMissionId_success() {
		NurseCallFacade facade = createFacade();
		Session session = createSession();
		Request newRequest = createRequest();
		Mission mission = createMission(5008L, newRequest.getRequestId(), session.getSessionId());
		NurseCall nurseCall = createNurseCall(mission.getMissionId(), 101L);
		CreateNurseCallRequest request = new CreateNurseCallRequest(null, "EMERGENCY", "도와주세요");

		when(bedStationService.getHomeContextByTabletId("TAB-05")).thenReturn(createHomeContext());
		when(sessionService.getOrCreateSession(101L, "TAB-05", 12L)).thenReturn(session);
		when(nurseCallService.hasActiveEmergencyNurseCall(101L)).thenReturn(false);
		when(requestService.createRequest(session.getSessionId(), 101L)).thenReturn(newRequest);
		when(requestService.getRequest(7003L)).thenReturn(newRequest);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(nurseCallRuntimeStateStoreProvider.getIfAvailable()).thenReturn(nurseCallRuntimeStateStore);
		when(missionService.createMission(
			newRequest.getRequestId(),
			session.getSessionId(),
			TaskType.NURSE_CALL,
			Intent.CALL_NURSE,
			InputType.TOUCH
		)).thenReturn(mission);
		when(nurseCallService.createNurseCall(5008L, 101L, NurseCallPriority.EMERGENCY)).thenReturn(nurseCall);

		CreateNurseCallResponse response = facade.createNurseCall("TAB-05", request, createPrincipal("TAB-05"));

		assertThat(response.nurseCallId()).isEqualTo(9001L);
		assertThat(response.missionId()).isEqualTo(5008L);
		assertThat(response.requestId()).isEqualTo(7003L);
		assertThat(response.priority()).isEqualTo("EMERGENCY");
		assertThat(response.cancelEnabled()).isTrue();
		verify(chatMessageService).createUserMessage(7003L, 3001L, 101L, "도와주세요");

		ArgumentCaptor<Object> springEventCaptor = ArgumentCaptor.forClass(Object.class);
		verify(eventPublisher).publishEvent(springEventCaptor.capture());
		assertThat(springEventCaptor.getValue()).isInstanceOf(NurseCallCreatedSpringEvent.class);
		NurseCallEvent event = ((NurseCallCreatedSpringEvent) springEventCaptor.getValue()).payload();
		assertThat(event.eventType()).isEqualTo(WebSocketEventType.NURSE_CALL_CREATED.name());
		assertThat(event.tabletId()).isEqualTo("TAB-05");
		assertThat(event.nurseCallId()).isEqualTo(9001L);
		assertThat(event.missionId()).isEqualTo(5008L);
		assertThat(event.requestId()).isEqualTo(7003L);
		assertThat(event.sessionId()).isEqualTo(3001L);
		assertThat(event.patientId()).isEqualTo(101L);
		assertThat(event.bedStationId()).isEqualTo(12L);
		assertThat(event.roomCode()).isEqualTo("301");
		assertThat(event.nurseCallStatus()).isEqualTo(NurseCallStatus.PENDING);
		assertThat(event.priority()).isEqualTo(NurseCallPriority.EMERGENCY);
		assertThat(event.createdAt()).isNotNull();
		assertThat(event.cancelEnabled()).isTrue();
		assertThat(event.message()).isEqualTo("간호사 호출이 생성되었습니다.");
		ArgumentCaptor<UpdateNurseCallRuntimeStateCommand> nurseCallRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateNurseCallRuntimeStateCommand.class);
		verify(nurseCallRuntimeStateStore).update(nurseCallRuntimeCaptor.capture());
		assertThat(nurseCallRuntimeCaptor.getValue().nurseCallId()).isEqualTo(9001L);
		assertThat(nurseCallRuntimeCaptor.getValue().missionId()).isEqualTo(5008L);
		assertThat(nurseCallRuntimeCaptor.getValue().patientId()).isEqualTo(101L);
		assertThat(nurseCallRuntimeCaptor.getValue().bedStationId()).isEqualTo(12L);
		assertThat(nurseCallRuntimeCaptor.getValue().nurseCallStatus()).isEqualTo(NurseCallStatus.PENDING);
		ArgumentCaptor<UpdateTabletRuntimeStateCommand> tabletRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateTabletRuntimeStateCommand.class);
		verify(tabletRuntimeStateStore).update(tabletRuntimeCaptor.capture());
		assertThat(tabletRuntimeCaptor.getValue().tabletId()).isEqualTo("TAB-05");
		assertThat(tabletRuntimeCaptor.getValue().sessionId()).isEqualTo(3001L);
		assertThat(tabletRuntimeCaptor.getValue().missionId()).isNull();
		assertThat(tabletRuntimeCaptor.getValue().nurseCallId()).isEqualTo(9001L);
		assertThat(tabletRuntimeCaptor.getValue().hasActiveSession()).isTrue();
		assertThat(tabletRuntimeCaptor.getValue().hasActiveMission()).isFalse();
		assertThat(tabletRuntimeCaptor.getValue().hasActiveNurseCall()).isTrue();
	}

	@Test
	@DisplayName("Redis runtime update failure does not break nurse call creation")
	void createNurseCall_runtimeUpdateFailure_doesNotBreakFlow() {
		NurseCallFacade facade = createFacade();
		Session session = createSession();
		Request newRequest = createRequest();
		Mission mission = createMission(5008L, newRequest.getRequestId(), session.getSessionId());
		NurseCall nurseCall = createNurseCall(mission.getMissionId(), 101L);
		CreateNurseCallRequest request = new CreateNurseCallRequest(null, "EMERGENCY", "도와주세요");

		when(bedStationService.getHomeContextByTabletId("TAB-05")).thenReturn(createHomeContext());
		when(sessionService.getOrCreateSession(101L, "TAB-05", 12L)).thenReturn(session);
		when(nurseCallService.hasActiveEmergencyNurseCall(101L)).thenReturn(false);
		when(requestService.createRequest(session.getSessionId(), 101L)).thenReturn(newRequest);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		doThrow(new RuntimeException("redis down"))
			.when(tabletRuntimeStateStore)
			.update(any(UpdateTabletRuntimeStateCommand.class));
		when(missionService.createMission(
			newRequest.getRequestId(),
			session.getSessionId(),
			TaskType.NURSE_CALL,
			Intent.CALL_NURSE,
			InputType.TOUCH
		)).thenReturn(mission);
		when(nurseCallService.createNurseCall(5008L, 101L, NurseCallPriority.EMERGENCY)).thenReturn(nurseCall);

		CreateNurseCallResponse response = facade.createNurseCall("TAB-05", request, createPrincipal("TAB-05"));

		assertThat(response.nurseCallId()).isEqualTo(9001L);
		verify(eventPublisher).publishEvent(any(NurseCallCreatedSpringEvent.class));
	}

	@Test
	@DisplayName("활성 세션이 없으면 SESSION_NOT_FOUND 예외가 발생한다")
	void createNurseCall_sessionNotFound() {
		NurseCallFacade facade = createFacade();
		CreateNurseCallRequest request = new CreateNurseCallRequest(null, "NORMAL", null);

		when(bedStationService.getHomeContextByTabletId("TAB-05")).thenReturn(createHomeContext());
		when(sessionService.getOrCreateSession(101L, "TAB-05", 12L)).thenThrow(new BusinessException(NurseCallErrorCode.SESSION_NOT_FOUND));

		assertThatThrownBy(() -> facade.createNurseCall("TAB-05", request, createPrincipal("TAB-05")))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.SESSION_NOT_FOUND));
	}

	@Test
	@DisplayName("진행 중인 긴급 호출이 있으면 신규 긴급 호출 시 ACTIVE_EMERGENCY_NURSE_CALL_CONFLICT 예외가 발생한다")
	void createNurseCall_alreadyActive() {
		NurseCallFacade facade = createFacade();
		CreateNurseCallRequest request = new CreateNurseCallRequest(null, "EMERGENCY", null);

		when(bedStationService.getHomeContextByTabletId("TAB-05")).thenReturn(createHomeContext());
		when(sessionService.getOrCreateSession(101L, "TAB-05", 12L)).thenReturn(createSession());
		when(nurseCallService.hasActiveEmergencyNurseCall(101L)).thenReturn(true);

		assertThatThrownBy(() -> facade.createNurseCall("TAB-05", request, createPrincipal("TAB-05")))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.ACTIVE_EMERGENCY_NURSE_CALL_CONFLICT));
	}

	@Test
	@DisplayName("priority 값이 유효하지 않으면 INVALID_PRIORITY 예외가 발생한다")
	void createNurseCall_invalidPriority() {
		NurseCallFacade facade = createFacade();
		CreateNurseCallRequest request = new CreateNurseCallRequest(null, "URGENT", null);

		assertThatThrownBy(() -> facade.createNurseCall("TAB-05", request, createPrincipal("TAB-05")))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.INVALID_PRIORITY));
		verify(bedStationService, never()).getHomeContextByTabletId(any());
	}

	@Test
	@DisplayName("기존 missionId를 찾을 수 없으면 MISSION_NOT_FOUND 예외가 발생한다")
	void createNurseCall_missionNotFound() {
		NurseCallFacade facade = createFacade();
		CreateNurseCallRequest request = new CreateNurseCallRequest(999L, "NORMAL", null);

		when(bedStationService.getHomeContextByTabletId("TAB-05")).thenReturn(createHomeContext());
		when(sessionService.getOrCreateSession(101L, "TAB-05", 12L)).thenReturn(createSession());
		when(missionService.findMission(999L)).thenReturn(Optional.empty());

		assertThatThrownBy(() -> facade.createNurseCall("TAB-05", request, createPrincipal("TAB-05")))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.MISSION_NOT_FOUND));
	}

	private NurseCallFacade createFacade() {
		return new NurseCallFacade(
			tabletService,
			bedStationService,
			patientService,
			sessionService,
			requestService,
			missionService,
			nurseCallService,
			chatMessageService,
			new NurseCallConverter(),
			eventPublisher,
			tabletRuntimeStateStoreProvider,
			nurseCallRuntimeStateStoreProvider
		);
	}

	private BedStationHomeContext createHomeContext() {
		return new BedStationHomeContext(12L, "301", "1", 101L, "ROBOT-01");
	}

	private Session createSession() {
		Session session = Session.create(101L, "TAB-05", 12L);
		setField(session, "sessionId", 3001L);
		return session;
	}

	private Request createRequest() {
		Request request = Request.create(3001L, 101L);
		setField(request, "requestId", 7003L);
		return request;
	}

	private Mission createMission(Long missionId, Long requestId, Long sessionId) {
		Mission mission = Mission.create(requestId, sessionId, TaskType.NURSE_CALL, Intent.CALL_NURSE, InputType.TOUCH);
		setField(mission, "missionId", missionId);
		return mission;
	}

	private NurseCall createNurseCall(Long missionId, Long patientId) {
		NurseCall nurseCall = NurseCall.create(missionId, patientId, NurseCallPriority.EMERGENCY);
		setField(nurseCall, "nurseCallId", 9001L);
		return nurseCall;
	}

	private JwtAuthenticationPrincipal createPrincipal(String tabletId) {
		return new JwtAuthenticationPrincipal(tabletId, TokenType.TABLET, tabletId, 101L, 12L, null, null, null, null);
	}
}
