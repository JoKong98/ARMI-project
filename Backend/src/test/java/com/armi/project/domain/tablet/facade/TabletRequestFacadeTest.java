package com.armi.project.domain.tablet.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.agent.client.AgentHealthClient;
import com.armi.project.agent.client.AgentPlanClient;
import com.armi.project.agent.dto.request.AgentPlanRequest;
import com.armi.project.agent.dto.response.AgentPlanResponse;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.agent.service.AgentPlanActionExecutionContext;
import com.armi.project.agent.service.AgentPlanActionService;
import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.RequestErrorCode;
import com.armi.project.controlpc.service.RobotControlDispatchService;
import com.armi.project.controlpc.dto.EmergencyStopDispatchCommand;
import com.armi.project.controlpc.dto.RobotControlDispatchResult;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.patient.service.PatientService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.request.service.RequestService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.tablet.converter.TabletRequestConverter;
import com.armi.project.domain.tablet.dto.request.PatientRequestCreateRequest;
import com.armi.project.domain.tablet.dto.response.EmergencyStopResponse;
import com.armi.project.domain.tablet.dto.response.PatientRequestCreateResponse;
import com.armi.project.domain.tablet.entity.Tablet;
import com.armi.project.domain.tablet.service.TabletService;

@ExtendWith(MockitoExtension.class)
class TabletRequestFacadeTest {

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
	private ChatMessageService chatMessageService;

	@Mock
	private AgentPlanClient agentPlanClient;

	@Mock
	private AgentHealthClient agentHealthClient;

	@Mock
	private AgentPlanActionService agentPlanActionService;

	@Mock
	private RobotControlDispatchService robotControlDispatchService;

	@Test
	@DisplayName("Creates patient request and calls Agent Plan")
	void createRequest_callsAgentPlan_success() {
		TabletRequestFacade facade = createFacade();
		PatientRequestCreateRequest request = new PatientRequestCreateRequest(InputType.VOICE, "bring juice", null);
		Session session = createSession();
		Request newRequest = createRequest();
		ChatMessage chatMessage = createChatMessage(newRequest.getRequestId(), session.getSessionId(), "bring juice");

		stubRequestCreation(session, newRequest, chatMessage, "bring juice");
		when(requestService.changeStatus(newRequest, RequestStatus.AI_PROCESSING)).thenAnswer(invocation -> {
			newRequest.changeStatus(RequestStatus.AI_PROCESSING);
			return newRequest;
		});
		when(agentHealthClient.isAgentReady()).thenReturn(true);
		when(agentPlanClient.call(any(AgentPlanRequest.class))).thenReturn(createAgentPlanResponse());

		PatientRequestCreateResponse response = facade.createRequest(
			"TAB-05",
			request,
			createPrincipal("TAB-05")
		);

		assertThat(response.requestId()).isEqualTo(7001L);
		assertThat(response.sessionId()).isEqualTo(3001L);
		assertThat(response.chatMessageId()).isEqualTo(11001L);
		assertThat(response.requestStatus()).isEqualTo("AI_PROCESSING");

		ArgumentCaptor<AgentPlanRequest> captor = ArgumentCaptor.forClass(AgentPlanRequest.class);
		verify(agentPlanClient).call(captor.capture());
		AgentPlanRequest payload = captor.getValue();

		assertThat(payload.requestId()).isEqualTo(7001L);
		assertThat(payload.sessionId()).isEqualTo(3001L);
		assertThat(payload.tabletId()).isEqualTo("TAB-05");
		assertThat(payload.patientId()).isEqualTo(101L);
		assertThat(payload.utterance()).isEqualTo("bring juice");
		assertThat(payload.quickActionCode()).isNull();
		assertThat(payload.metadata().bedStationId()).isEqualTo(12L);
		assertThat(payload.metadata().roomCode()).isEqualTo("501");
		assertThat(payload.metadata().bedNumber()).isEqualTo("A");
		assertThat(payload.metadata().deviceId()).isEqualTo("ROBOT-01");
		assertThat(payload.metadata().requestedAt()).isNotNull();
		verify(agentPlanActionService).execute(
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any(AgentPlanActionExecutionContext.class)
		);
	}

	@Test
	@DisplayName("Agent Plan failure marks request as FAILED and propagates exception")
	void createRequest_agentPlanFailure_marksRequestFailedAndPropagates() {
		TabletRequestFacade facade = createFacade();
		PatientRequestCreateRequest request = new PatientRequestCreateRequest(InputType.VOICE, "bring juice", null);
		Session session = createSession();
		Request newRequest = createRequest();
		ChatMessage chatMessage = createChatMessage(newRequest.getRequestId(), session.getSessionId(), "bring juice");
		AgentClientException exception = new AgentClientException(
			AgentClientFailureType.AGENT_UNAVAILABLE,
			"Agent Plan failed."
		);

		stubRequestCreation(session, newRequest, chatMessage, "bring juice");
		when(requestService.changeStatus(newRequest, RequestStatus.AI_PROCESSING)).thenAnswer(invocation -> {
			newRequest.changeStatus(RequestStatus.AI_PROCESSING);
			return newRequest;
		});
		when(agentHealthClient.isAgentReady()).thenReturn(true);
		when(agentPlanClient.call(any(AgentPlanRequest.class))).thenThrow(exception);
		stubFailRequest(newRequest);

		assertThatThrownBy(() -> facade.createRequest("TAB-05", request, createPrincipal("TAB-05")))
			.isSameAs(exception);

		assertThat(newRequest.getRequestStatus()).isEqualTo(RequestStatus.FAILED);
		verify(requestService).failRequest(newRequest);
		verify(missionService, never()).createAgentPlanMission(any(), any(), any());
		verify(missionService, never()).failMission(any(), any());
	}

	@Test
	@DisplayName("Agent action execution failure marks request as FAILED and propagates exception")
	void createRequest_agentActionFailure_marksRequestFailedAndPropagates() {
		TabletRequestFacade facade = createFacade();
		PatientRequestCreateRequest request = new PatientRequestCreateRequest(InputType.VOICE, "bring water", null);
		Session session = createSession();
		Request newRequest = createRequest();
		ChatMessage chatMessage = createChatMessage(newRequest.getRequestId(), session.getSessionId(), "bring water");
		AgentPlanResponse agentPlanResponse = createAgentPlanResponse();
		AgentClientException exception = new AgentClientException(
			AgentClientFailureType.INVALID_RESPONSE,
			"Required Agent action failed."
		);

		stubRequestCreation(session, newRequest, chatMessage, "bring water");
		when(requestService.changeStatus(newRequest, RequestStatus.AI_PROCESSING)).thenAnswer(invocation -> {
			newRequest.changeStatus(RequestStatus.AI_PROCESSING);
			return newRequest;
		});
		when(agentHealthClient.isAgentReady()).thenReturn(true);
		when(agentPlanClient.call(any(AgentPlanRequest.class))).thenReturn(agentPlanResponse);
		stubFailRequest(newRequest);
		when(agentPlanActionService.execute(
			eq(agentPlanResponse.data()),
			org.mockito.ArgumentMatchers.any(AgentPlanActionExecutionContext.class)
		)).thenThrow(exception);

		assertThatThrownBy(() -> facade.createRequest("TAB-05", request, createPrincipal("TAB-05")))
			.isSameAs(exception);

		assertThat(newRequest.getRequestStatus()).isEqualTo(RequestStatus.FAILED);
		verify(requestService).failRequest(newRequest);
		verify(agentPlanActionService).execute(
			eq(agentPlanResponse.data()),
			org.mockito.ArgumentMatchers.any(AgentPlanActionExecutionContext.class)
		);
	}

	@Test
	@DisplayName("Agent Health is not ready marks request as FAILED and skips Agent Plan call")
	void createRequest_agentHealthNotReady_marksRequestFailedAndSkipsPlanCall() {
		TabletRequestFacade facade = createFacade();
		PatientRequestCreateRequest request = new PatientRequestCreateRequest(InputType.VOICE, "bring juice", null);
		Session session = createSession();
		Request newRequest = createRequest();
		ChatMessage chatMessage = createChatMessage(newRequest.getRequestId(), session.getSessionId(), "bring juice");

		stubRequestCreation(session, newRequest, chatMessage, "bring juice");
		when(agentHealthClient.isAgentReady()).thenReturn(false);
		stubFailRequest(newRequest);

		assertThatThrownBy(() -> facade.createRequest("TAB-05", request, createPrincipal("TAB-05")))
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.AGENT_UNAVAILABLE));

		assertThat(newRequest.getRequestStatus()).isEqualTo(RequestStatus.FAILED);
		verify(requestService).failRequest(newRequest);
		verify(requestService, never()).changeStatus(newRequest, RequestStatus.AI_PROCESSING);
		verify(agentPlanClient, never()).call(any(AgentPlanRequest.class));
		verify(agentPlanActionService, never()).execute(any(), any());
	}

	@Test
	@DisplayName("Emergency stop returns stopped mission response")
	void emergencyStop_success() {
		TabletRequestFacade facade = createFacade();
		Session session = createSession();
		stubEmergencyStopContext(session);
		when(robotControlDispatchService.emergencyStop(any(EmergencyStopDispatchCommand.class)))
			.thenReturn(RobotControlDispatchResult.success(5008L, new com.armi.project.controlpc.dto.ControlSubmitResult(
				true,
				"SUCCESS",
				RobotControlDispatchService.SAFETY_STOP_TASK_STATUS,
				RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE,
				"accepted",
				null,
				null,
				null,
				null,
				0,
				0L
			)));

		EmergencyStopResponse response = facade.emergencyStop("TAB-05", createPrincipal("TAB-05"));

		ArgumentCaptor<EmergencyStopDispatchCommand> captor =
			ArgumentCaptor.forClass(EmergencyStopDispatchCommand.class);
		assertThat(response.missionId()).isEqualTo(5008L);
		assertThat(response.robotId()).isEqualTo("ROBOT-01");
		assertThat(response.missionStatus()).isEqualTo("CANCELED");
		assertThat(response.taskStatus()).isEqualTo(RobotControlDispatchService.SAFETY_STOP_TASK_STATUS);
		assertThat(response.errorCode()).isEqualTo(RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE);
		assertThat(response.failReason()).isEqualTo(RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON);
		verify(robotControlDispatchService).emergencyStop(captor.capture());
		assertThat(captor.getValue().tabletId()).isEqualTo("TAB-05");
		assertThat(captor.getValue().robotId()).isEqualTo("ROBOT-01");
		assertThat(captor.getValue().sessionId()).isEqualTo(3001L);
	}

	@Test
	@DisplayName("Emergency stop maps missing active mission to RequestErrorCode")
	void emergencyStop_activeMissionNotFound_mapsErrorCode() {
		assertEmergencyStopFailureMapping(
			RobotControlDispatchService.ACTIVE_MISSION_NOT_FOUND_ERROR_CODE,
			RequestErrorCode.ACTIVE_MISSION_NOT_FOUND
		);
	}

	@Test
	@DisplayName("Emergency stop maps missing robot id to RequestErrorCode")
	void emergencyStop_robotIdNotFound_mapsErrorCode() {
		assertEmergencyStopFailureMapping(
			RobotControlDispatchService.ROBOT_ID_NOT_FOUND_ERROR_CODE,
			RequestErrorCode.ROBOT_ID_NOT_FOUND
		);
	}

	@Test
	@DisplayName("Emergency stop maps Control PC failure to RequestErrorCode")
	void emergencyStop_controlPcFailure_mapsErrorCode() {
		assertEmergencyStopFailureMapping(
			RobotControlDispatchService.CONTROL_PC_CLIENT_EXCEPTION_ERROR_CODE,
			RequestErrorCode.CONTROL_PC_REQUEST_FAILED
		);
	}

	private void stubRequestCreation(
		Session session,
		Request newRequest,
		ChatMessage chatMessage,
		String utterance
	) {
		when(tabletService.getActiveTablet("TAB-05")).thenReturn(Tablet.create("TAB-05", "HW-TAB-05"));
		when(bedStationService.getHomeContextByTabletId("TAB-05")).thenReturn(createHomeContext());
		when(sessionService.getOrCreateSession(101L, "TAB-05", 12L)).thenReturn(session);
		when(requestService.hasActiveRequestByPatient(101L)).thenReturn(false);
		when(missionService.hasActiveMission(3001L)).thenReturn(false);
		when(requestService.createRequest(3001L, 101L)).thenReturn(newRequest);
		when(chatMessageService.createUserMessage(7001L, 3001L, 101L, utterance)).thenReturn(chatMessage);
	}

	private void stubEmergencyStopContext(Session session) {
		when(tabletService.getActiveTablet("TAB-05")).thenReturn(Tablet.create("TAB-05", "HW-TAB-05"));
		when(bedStationService.getHomeContextByTabletId("TAB-05")).thenReturn(createHomeContext());
		when(sessionService.findActiveSession("TAB-05")).thenReturn(Optional.ofNullable(session));
	}

	private void assertEmergencyStopFailureMapping(String dispatchErrorCode, RequestErrorCode expectedErrorCode) {
		TabletRequestFacade facade = createFacade();
		stubEmergencyStopContext(createSession());
		when(robotControlDispatchService.emergencyStop(any(EmergencyStopDispatchCommand.class)))
			.thenReturn(RobotControlDispatchResult.failure(null, dispatchErrorCode, "failed"));

		assertThatThrownBy(() -> facade.emergencyStop("TAB-05", createPrincipal("TAB-05")))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode()).isEqualTo(expectedErrorCode));
	}

	private void stubFailRequest(Request newRequest) {
		when(requestService.failRequest(newRequest)).thenAnswer(invocation -> {
			newRequest.changeStatus(RequestStatus.FAILED);
			return newRequest;
		});
	}

	private TabletRequestFacade createFacade() {
		return new TabletRequestFacade(
			tabletService,
			bedStationService,
			patientService,
			sessionService,
			requestService,
			missionService,
			chatMessageService,
			new TabletRequestConverter(),
			agentHealthClient,
			agentPlanClient,
			agentPlanActionService,
			robotControlDispatchService
		);
	}

	private BedStationHomeContext createHomeContext() {
		return new BedStationHomeContext(12L, "501", "A", 101L, "ROBOT-01");
	}

	private Session createSession() {
		Session session = Session.create(101L, "TAB-05", 12L);
		setField(session, "sessionId", 3001L);
		return session;
	}

	private Request createRequest() {
		Request request = Request.create(3001L, 101L);
		setField(request, "requestId", 7001L);
		return request;
	}

	private ChatMessage createChatMessage(Long requestId, Long sessionId, String userText) {
		ChatMessage chatMessage = ChatMessage.create(requestId, sessionId, 101L, userText);
		setField(chatMessage, "chatMessageId", 11001L);
		return chatMessage;
	}

	private AgentPlanResponse createAgentPlanResponse() {
		return new AgentPlanResponse(
			true,
			new AgentPlanResponse.AgentPlanData(
				7001L,
				"request-7001",
				3001L,
				101L,
				AgentPlanResponse.AgentState.SUCCESS,
				TaskType.ROBOT_ACTION,
				Intent.DELIVER_OBJECT,
				0.94,
				AgentPlanResponse.Urgency.NORMAL,
				"Patient asked for water.",
				false,
				false,
				null,
				"I will bring water.",
				List.of(),
				new AgentPlanResponse.AgentPlanPayload(null, null, null, null, null),
				new AgentPlanResponse.AgentPlanLoopMeta(1, List.of(), "done", 10L),
				null
			),
			null
		);
	}

	private JwtAuthenticationPrincipal createPrincipal(String tabletId) {
		return new JwtAuthenticationPrincipal(tabletId, TokenType.TABLET, tabletId, 101L, 12L, null, null, null, null);
	}
}
