package com.armi.project.domain.tablet.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.EnumSource;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;

import com.armi.project.agent.client.AgentHealthClient;
import com.armi.project.agent.client.AgentPlanClient;
import com.armi.project.agent.dto.request.AgentPlanRequest;
import com.armi.project.agent.dto.response.AgentPlanResponse;
import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.agent.service.AgentPlanActionExecutionContext;
import com.armi.project.agent.service.AgentPlanActionExecutionResult;
import com.armi.project.agent.service.AgentPlanActionService;
import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.RequestErrorCode;
import com.armi.project.common.runtime.model.RobotRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.controlpc.dto.EmergencyStopDispatchCommand;
import com.armi.project.controlpc.dto.RobotControlDispatchResult;
import com.armi.project.controlpc.dto.RobotTaskDispatchCommand;
import com.armi.project.controlpc.service.RobotControlDispatchService;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.patient.service.PatientService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.request.service.RequestService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.tablet.converter.TabletRequestConverter;
import com.armi.project.domain.tablet.dto.request.PatientRequestCreateRequest;
import com.armi.project.domain.tablet.dto.request.QuickPutBackItemCode;
import com.armi.project.domain.tablet.dto.request.QuickPutBackRequest;
import com.armi.project.domain.tablet.dto.response.EmergencyStopResponse;
import com.armi.project.domain.tablet.dto.response.PatientRequestCreateResponse;
import com.armi.project.domain.tablet.dto.response.QuickPutBackResponse;
import com.armi.project.domain.tablet.dto.response.ReturnHomeResponse;
import com.armi.project.domain.tablet.entity.Tablet;
import com.armi.project.domain.tablet.service.TabletService;
import com.armi.project.realtime.publisher.RealtimePublisher;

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

	@Mock
	private RealtimePublisher realtimePublisher;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

	@Mock
	private MissionRuntimeStateStore missionRuntimeStateStore;

	@Mock
	private RobotRuntimeStateStore robotRuntimeStateStore;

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
		AgentPlanResponse agentPlanResponse = createAgentPlanResponse();
		when(agentPlanClient.call(any(AgentPlanRequest.class))).thenReturn(agentPlanResponse);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		Mission activeMission = createMission(5001L, MissionStatus.READY);
		when(missionService.findMission(5001L)).thenReturn(Optional.of(activeMission));
		stubAiResponse(chatMessage, agentPlanResponse.data());
		when(agentPlanActionService.execute(
			eq(agentPlanResponse.data()),
			any(AgentPlanActionExecutionContext.class)
		)).thenReturn(List.of(
			AgentPlanActionExecutionResult.success(
				"ACT-001",
				ActionType.SAVE_REQUEST_MISSION,
				"5001",
				"saved"
			),
			AgentPlanActionExecutionResult.success(
				"ACT-002",
				ActionType.TRIGGER_NURSE_CALL,
				"9001",
				"nurse call triggered"
			)
		));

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
			any(),
			any(AgentPlanActionExecutionContext.class)
		);
		InOrder realtimeOrder = inOrder(realtimePublisher);
		realtimeOrder.verify(realtimePublisher).publishTabletRequestReceived("TAB-05", 7001L, 3001L, "RECEIVED");
		realtimeOrder.verify(realtimePublisher)
			.publishTabletChatMessageCreated("TAB-05", 3001L, 11001L, "USER", "bring juice");
		realtimeOrder.verify(realtimePublisher).publishSessionChatMessage(
			eq("TAB-05"),
			eq(3001L),
			eq(11001L),
			eq("USER"),
			eq("bring juice"),
			isNull(),
			isNull(),
			any()
		);
		realtimeOrder.verify(realtimePublisher).publishTabletAiResponse("TAB-05", 7001L, 3001L, "I will bring water.");
		realtimeOrder.verify(realtimePublisher)
			.publishTabletChatMessageCreated("TAB-05", 3001L, 11001L, "AI", "I will bring water.");
		realtimeOrder.verify(realtimePublisher).publishSessionChatMessage(
			eq("TAB-05"),
			eq(3001L),
			eq(11001L),
			eq("AI"),
			eq("I will bring water."),
			eq(Intent.DELIVER_OBJECT.name()),
			isNull(),
			any()
		);
		realtimeOrder.verify(realtimePublisher).publishTabletMissionCreated(
			"TAB-05",
			5001L,
			7001L,
			3001L,
			TaskType.ROBOT_ACTION.name(),
			Intent.DELIVER_OBJECT.name(),
			com.armi.project.domain.mission.entity.MissionStatus.READY
		);

		ArgumentCaptor<UpdateTabletRuntimeStateCommand> tabletRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateTabletRuntimeStateCommand.class);
		verify(tabletRuntimeStateStore, times(2)).update(tabletRuntimeCaptor.capture());

		List<UpdateTabletRuntimeStateCommand> tabletRuntimeUpdates = tabletRuntimeCaptor.getAllValues();
		assertThat(tabletRuntimeUpdates).hasSize(2);

		UpdateTabletRuntimeStateCommand initialRuntimeUpdate = tabletRuntimeUpdates.get(0);
		assertThat(initialRuntimeUpdate.tabletId()).isEqualTo("TAB-05");
		assertThat(initialRuntimeUpdate.sessionId()).isEqualTo(3001L);
		assertThat(initialRuntimeUpdate.hasActiveSession()).isTrue();
		assertThat(initialRuntimeUpdate.missionId()).isNull();
		assertThat(initialRuntimeUpdate.hasActiveMission()).isFalse();
		assertThat(initialRuntimeUpdate.nurseCallId()).isNull();
		assertThat(initialRuntimeUpdate.hasActiveNurseCall()).isFalse();

		UpdateTabletRuntimeStateCommand finalRuntimeUpdate = tabletRuntimeUpdates.get(1);
		assertThat(finalRuntimeUpdate.tabletId()).isEqualTo("TAB-05");
		assertThat(finalRuntimeUpdate.sessionId()).isEqualTo(3001L);
		assertThat(finalRuntimeUpdate.hasActiveSession()).isTrue();
		assertThat(finalRuntimeUpdate.missionId()).isEqualTo(5001L);
		assertThat(finalRuntimeUpdate.hasActiveMission()).isTrue();
		assertThat(finalRuntimeUpdate.nurseCallId()).isEqualTo(9001L);
		assertThat(finalRuntimeUpdate.hasActiveNurseCall()).isTrue();

		ArgumentCaptor<UpdateMissionRuntimeStateCommand> missionRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateMissionRuntimeStateCommand.class);
		verify(missionRuntimeStateStore).update(missionRuntimeCaptor.capture());
		assertThat(missionRuntimeCaptor.getValue().missionId()).isEqualTo(5001L);
		assertThat(missionRuntimeCaptor.getValue().requestId()).isEqualTo(7001L);
		assertThat(missionRuntimeCaptor.getValue().sessionId()).isEqualTo(3001L);
		assertThat(missionRuntimeCaptor.getValue().tabletId()).isEqualTo("TAB-05");
		assertThat(missionRuntimeCaptor.getValue().missionStatus())
			.isEqualTo(com.armi.project.domain.mission.entity.MissionStatus.READY);
	}

	@Test
	@DisplayName("Agent가 재질문을 요구하면 CONFIRMATION_REQUIRED 이벤트를 발행한다")
	void createRequest_confirmationRequired_publishesRealtimeEvent() {
		TabletRequestFacade facade = createFacade();
		PatientRequestCreateRequest request = new PatientRequestCreateRequest(InputType.VOICE, "물 좀 가져다줘", null);
		Session session = createSession();
		Request newRequest = createRequest();
		ChatMessage chatMessage = createChatMessage(newRequest.getRequestId(), session.getSessionId(), "물 좀 가져다줘");
		AgentPlanResponse agentPlanResponse = createConfirmationAgentPlanResponse();

		stubRequestCreation(session, newRequest, chatMessage, "물 좀 가져다줘");
		when(requestService.changeStatus(newRequest, RequestStatus.AI_PROCESSING)).thenAnswer(invocation -> {
			newRequest.changeStatus(RequestStatus.AI_PROCESSING);
			return newRequest;
		});
		when(requestService.changeStatus(newRequest, RequestStatus.COMPLETED)).thenAnswer(invocation -> {
			newRequest.changeStatus(RequestStatus.COMPLETED);
			return newRequest;
		});
		when(agentHealthClient.isAgentReady()).thenReturn(true);
		when(agentPlanClient.call(any(AgentPlanRequest.class))).thenReturn(agentPlanResponse);
		stubAiResponse(chatMessage, agentPlanResponse.data());
		when(agentPlanActionService.execute(
			eq(agentPlanResponse.data()),
			any(AgentPlanActionExecutionContext.class)
		)).thenReturn(List.of());

		facade.createRequest("TAB-05", request, createPrincipal("TAB-05"));

		InOrder realtimeOrder = inOrder(realtimePublisher);
		realtimeOrder.verify(realtimePublisher).publishTabletRequestReceived("TAB-05", 7001L, 3001L, "RECEIVED");
		realtimeOrder.verify(realtimePublisher)
			.publishTabletChatMessageCreated("TAB-05", 3001L, 11001L, "USER", "물 좀 가져다줘");
		realtimeOrder.verify(realtimePublisher).publishSessionChatMessage(
			eq("TAB-05"),
			eq(3001L),
			eq(11001L),
			eq("USER"),
			eq("물 좀 가져다줘"),
			isNull(),
			isNull(),
			any()
		);
		realtimeOrder.verify(realtimePublisher).publishTabletAiResponse("TAB-05", 7001L, 3001L, "어떤 음료를 원하시나요?");
		realtimeOrder.verify(realtimePublisher)
			.publishTabletChatMessageCreated("TAB-05", 3001L, 11001L, "AI", "어떤 음료를 원하시나요?");
		realtimeOrder.verify(realtimePublisher).publishSessionChatMessage(
			eq("TAB-05"),
			eq(3001L),
			eq(11001L),
			eq("AI"),
			eq("어떤 음료를 원하시나요?"),
			eq(Intent.DELIVER_OBJECT.name()),
			isNull(),
			any()
		);
		realtimeOrder.verify(realtimePublisher).publishTabletConfirmationRequired(
			"TAB-05",
			7001L,
			3001L,
			11001L,
			"어떤 음료를 원하시나요?",
			Intent.DELIVER_OBJECT.name()
		);
		realtimeOrder.verify(realtimePublisher).publishSessionConfirmationRequired(
			eq("TAB-05"),
			eq(3001L),
			eq("AI"),
			eq("어떤 음료를 원하시나요?"),
			eq(Intent.DELIVER_OBJECT.name()),
			isNull(),
			eq(true),
			any()
		);
		verify(realtimePublisher, never()).publishTabletMissionCreated(any(), any(), any(), any(), any(), any(), any());
	}

	@Test
	@DisplayName("Mission created event is skipped when SAVE_REQUEST_MISSION result has no valid mission id")
	void createRequest_invalidMissionResult_skipsMissionCreatedEvent() {
		TabletRequestFacade facade = createFacade();
		PatientRequestCreateRequest request = new PatientRequestCreateRequest(InputType.VOICE, "bring juice", null);
		Session session = createSession();
		Request newRequest = createRequest();
		ChatMessage chatMessage = createChatMessage(newRequest.getRequestId(), session.getSessionId(), "bring juice");
		AgentPlanResponse agentPlanResponse = createAgentPlanResponse();

		stubRequestCreation(session, newRequest, chatMessage, "bring juice");
		when(requestService.changeStatus(newRequest, RequestStatus.AI_PROCESSING)).thenAnswer(invocation -> {
			newRequest.changeStatus(RequestStatus.AI_PROCESSING);
			return newRequest;
		});
		when(agentHealthClient.isAgentReady()).thenReturn(true);
		when(agentPlanClient.call(any(AgentPlanRequest.class))).thenReturn(agentPlanResponse);
		stubAiResponse(chatMessage, agentPlanResponse.data());
		when(agentPlanActionService.execute(
			eq(agentPlanResponse.data()),
			any(AgentPlanActionExecutionContext.class)
		)).thenReturn(List.of(
			AgentPlanActionExecutionResult.failure(
				"ACT-001",
				ActionType.SAVE_REQUEST_MISSION,
				"SAVE_FAILED",
				"failed"
			),
			AgentPlanActionExecutionResult.success(
				"ACT-002",
				ActionType.SAVE_REQUEST_MISSION,
				null,
				"missing mission id"
			),
			AgentPlanActionExecutionResult.success(
				"ACT-003",
				ActionType.SAVE_REQUEST_MISSION,
				"not-number",
				"invalid mission id"
			)
		));

		PatientRequestCreateResponse response = facade.createRequest(
			"TAB-05",
			request,
			createPrincipal("TAB-05")
		);

		assertThat(response.requestId()).isEqualTo(7001L);
		verify(realtimePublisher, never()).publishTabletMissionCreated(any(), any(), any(), any(), any(), any(), any());
	}

	@Test
	@DisplayName("Realtime publish failure does not break patient request handling")
	void createRequest_realtimePublishFailure_doesNotBreakRequestHandling() {
		TabletRequestFacade facade = createFacade();
		PatientRequestCreateRequest request = new PatientRequestCreateRequest(InputType.VOICE, "bring juice", null);
		Session session = createSession();
		Request newRequest = createRequest();
		ChatMessage chatMessage = createChatMessage(newRequest.getRequestId(), session.getSessionId(), "bring juice");
		AgentPlanResponse agentPlanResponse = createAgentPlanResponse();

		stubRequestCreation(session, newRequest, chatMessage, "bring juice");
		doThrow(new RuntimeException("websocket down"))
			.when(realtimePublisher)
			.publishTabletRequestReceived("TAB-05", 7001L, 3001L, "RECEIVED");
		when(requestService.changeStatus(newRequest, RequestStatus.AI_PROCESSING)).thenAnswer(invocation -> {
			newRequest.changeStatus(RequestStatus.AI_PROCESSING);
			return newRequest;
		});
		when(agentHealthClient.isAgentReady()).thenReturn(true);
		when(agentPlanClient.call(any(AgentPlanRequest.class))).thenReturn(agentPlanResponse);
		stubAiResponse(chatMessage, agentPlanResponse.data());
		when(agentPlanActionService.execute(
			eq(agentPlanResponse.data()),
			any(AgentPlanActionExecutionContext.class)
		)).thenReturn(List.of());

		PatientRequestCreateResponse response = facade.createRequest(
			"TAB-05",
			request,
			createPrincipal("TAB-05")
		);

		assertThat(response.requestId()).isEqualTo(7001L);
		verify(agentPlanClient).call(any(AgentPlanRequest.class));
	}

	@Test
	@DisplayName("Redis runtime update failure does not break patient request handling")
	void createRequest_runtimeUpdateFailure_doesNotBreakRequestHandling() {
		TabletRequestFacade facade = createFacade();
		PatientRequestCreateRequest request = new PatientRequestCreateRequest(InputType.VOICE, "bring juice", null);
		Session session = createSession();
		Request newRequest = createRequest();
		ChatMessage chatMessage = createChatMessage(newRequest.getRequestId(), session.getSessionId(), "bring juice");
		AgentPlanResponse agentPlanResponse = createAgentPlanResponse();

		stubRequestCreation(session, newRequest, chatMessage, "bring juice");
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		doThrow(new RuntimeException("redis down"))
			.when(tabletRuntimeStateStore)
			.update(any(UpdateTabletRuntimeStateCommand.class));
		when(requestService.changeStatus(newRequest, RequestStatus.AI_PROCESSING)).thenAnswer(invocation -> {
			newRequest.changeStatus(RequestStatus.AI_PROCESSING);
			return newRequest;
		});
		when(agentHealthClient.isAgentReady()).thenReturn(true);
		when(agentPlanClient.call(any(AgentPlanRequest.class))).thenReturn(agentPlanResponse);
		stubAiResponse(chatMessage, agentPlanResponse.data());
		when(agentPlanActionService.execute(
			eq(agentPlanResponse.data()),
			any(AgentPlanActionExecutionContext.class)
		)).thenReturn(List.of());

		PatientRequestCreateResponse response = facade.createRequest(
			"TAB-05",
			request,
			createPrincipal("TAB-05")
		);

		assertThat(response.requestId()).isEqualTo(7001L);
		verify(agentPlanClient).call(any(AgentPlanRequest.class));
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
		verify(realtimePublisher).publishTabletError("TAB-05", 7001L, 3001L, "Agent Plan failed.");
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
		stubAiResponse(chatMessage, agentPlanResponse.data());
		stubFailRequest(newRequest);
		when(agentPlanActionService.execute(
			eq(agentPlanResponse.data()),
			any(AgentPlanActionExecutionContext.class)
		)).thenThrow(exception);

		assertThatThrownBy(() -> facade.createRequest("TAB-05", request, createPrincipal("TAB-05")))
			.isSameAs(exception);

		assertThat(newRequest.getRequestStatus()).isEqualTo(RequestStatus.FAILED);
		verify(requestService).failRequest(newRequest);
		verify(agentPlanActionService).execute(
			eq(agentPlanResponse.data()),
			any(AgentPlanActionExecutionContext.class)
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
				"ctrl-fake-id",
				RobotControlDispatchService.SAFETY_STOP_TASK_STATUS,
				"accepted",
				RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE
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
		verify(realtimePublisher).publishTabletSafetyStop(
			"TAB-05",
			5008L,
			"ROBOT-01",
			RobotControlDispatchService.SAFETY_STOP_TASK_STATUS,
			"accepted",
			RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE
		);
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

	@Test
	@DisplayName("Return Home creates request and mission without Agent")
	void returnHome_createsRequestAndMission() {
		TabletRequestFacade facade = createFacade();
		Session session = createSession();
		Request newRequest = createRequest();
		Mission mission = createReturnHomeMission(5010L, MissionStatus.RECEIVED);
		Mission readyMission = createReturnHomeMission(5010L, MissionStatus.READY);
		stubReturnHomeContext(session, newRequest, mission, readyMission, RobotRuntimeStatus.STOPPED);
		when(robotControlDispatchService.dispatchRobotTask(any())).thenReturn(RobotControlDispatchResult.success(
			5010L,
			new com.armi.project.controlpc.dto.ControlSubmitResult(true, "ctrl-home", "RECEIVED", "accepted", null)
		));

		ReturnHomeResponse response = facade.returnHome("TAB-05", null, createPrincipal("TAB-05"));

		assertThat(response.missionId()).isEqualTo(5010L);
		assertThat(response.requestId()).isEqualTo(7001L);
		assertThat(response.robotId()).isEqualTo("ROBOT-01");
		assertThat(response.missionStatus()).isEqualTo("IN_PROGRESS");
		assertThat(response.taskStatus()).isEqualTo("RECEIVED");
		assertThat(response.controlRequestId()).isEqualTo("ctrl-home");
		verify(requestService).createRequest(3001L, 101L);
		verify(missionService).createMission(
			7001L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.RETURN_HOME,
			InputType.QUICK_BUTTON
		);
		verify(missionService).markReady(5010L);
		verify(agentPlanClient, never()).call(any());
		verify(agentPlanActionService, never()).execute(any(), any());
	}

	@Test
	@DisplayName("Return Home initializes mission and tablet runtime state")
	void returnHome_initializesRuntimeState() {
		TabletRequestFacade facade = createFacade();
		Session session = createSession();
		Request newRequest = createRequest();
		Mission mission = createReturnHomeMission(5010L, MissionStatus.RECEIVED);
		Mission readyMission = createReturnHomeMission(5010L, MissionStatus.READY);
		stubReturnHomeContext(session, newRequest, mission, readyMission, RobotRuntimeStatus.ERROR);
		when(robotControlDispatchService.dispatchRobotTask(any())).thenReturn(RobotControlDispatchResult.success(
			5010L,
			new com.armi.project.controlpc.dto.ControlSubmitResult(true, "ctrl-home", "RECEIVED", "accepted", null)
		));

		facade.returnHome("TAB-05", null, createPrincipal("TAB-05"));

		ArgumentCaptor<UpdateMissionRuntimeStateCommand> missionRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateMissionRuntimeStateCommand.class);
		verify(missionRuntimeStateStore).update(missionRuntimeCaptor.capture());
		assertThat(missionRuntimeCaptor.getValue().missionId()).isEqualTo(5010L);
		assertThat(missionRuntimeCaptor.getValue().requestId()).isEqualTo(7001L);
		assertThat(missionRuntimeCaptor.getValue().sessionId()).isEqualTo(3001L);
		assertThat(missionRuntimeCaptor.getValue().tabletId()).isEqualTo("TAB-05");
		assertThat(missionRuntimeCaptor.getValue().robotId()).isEqualTo("ROBOT-01");
		assertThat(missionRuntimeCaptor.getValue().intent()).isEqualTo(Intent.RETURN_HOME);
		assertThat(missionRuntimeCaptor.getValue().missionStatus()).isEqualTo(MissionStatus.READY);

		ArgumentCaptor<UpdateTabletRuntimeStateCommand> tabletRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateTabletRuntimeStateCommand.class);
		verify(tabletRuntimeStateStore).update(tabletRuntimeCaptor.capture());
		assertThat(tabletRuntimeCaptor.getValue().tabletId()).isEqualTo("TAB-05");
		assertThat(tabletRuntimeCaptor.getValue().missionId()).isEqualTo(5010L);
		assertThat(tabletRuntimeCaptor.getValue().robotId()).isEqualTo("ROBOT-01");
		assertThat(tabletRuntimeCaptor.getValue().hasActiveMission()).isTrue();
		verify(realtimePublisher).publishTabletMissionCreated(
			"TAB-05",
			5010L,
			7001L,
			3001L,
			TaskType.ROBOT_ACTION.name(),
			Intent.RETURN_HOME.name(),
			MissionStatus.IN_PROGRESS
		);
	}

	@Test
	@DisplayName("Return Home blocks EXECUTING robot before creating request")
	void returnHome_blocksExecutingRobot() {
		TabletRequestFacade facade = createFacade();
		stubReturnHomeRuntimeOnly(RobotRuntimeStatus.EXECUTING);

		assertThatThrownBy(() -> facade.returnHome("TAB-05", null, createPrincipal("TAB-05")))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(RequestErrorCode.MISSION_ALREADY_IN_PROGRESS));

		verify(requestService, never()).createRequest(any(), any());
		verify(robotControlDispatchService, never()).dispatchRobotTask(any());
	}

	@Test
	@DisplayName("Return Home allows STOPPED robot")
	void returnHome_allowsStoppedRobot() {
		assertReturnHomeAllowed(RobotRuntimeStatus.STOPPED);
	}

	@Test
	@DisplayName("Return Home allows ERROR robot")
	void returnHome_allowsErrorRobot() {
		assertReturnHomeAllowed(RobotRuntimeStatus.ERROR);
	}

	@Test
	@DisplayName("Return Home blocks duplicate RETURNING_HOME robot")
	void returnHome_blocksDuplicateReturningHome() {
		TabletRequestFacade facade = createFacade();
		stubReturnHomeRuntimeOnly(RobotRuntimeStatus.RETURNING_HOME);

		assertThatThrownBy(() -> facade.returnHome("TAB-05", null, createPrincipal("TAB-05")))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(RequestErrorCode.MISSION_ALREADY_IN_PROGRESS));

		verify(requestService, never()).createRequest(any(), any());
		verify(robotControlDispatchService, never()).dispatchRobotTask(any());
	}

	@Test
	@DisplayName("Quick put-back creates request chat message and mission without Agent")
	void putBackQuickItem_createsRequestChatMessageAndMission() {
		TabletRequestFacade facade = createFacade();
		Session session = createSession();
		Request newRequest = createRequest();
		ChatMessage chatMessage = createChatMessage(7001L, 3001L, "PUT_BACK CELL_PHONE");
		Mission mission = createQuickPutBackMission(5011L, MissionStatus.RECEIVED);
		Mission readyMission = createQuickPutBackMission(5011L, MissionStatus.READY);
		stubQuickPutBackContext(session, newRequest, chatMessage, mission, readyMission, RobotRuntimeStatus.IDLE);
		when(robotControlDispatchService.dispatchRobotTask(any())).thenReturn(RobotControlDispatchResult.success(
			5011L,
			new com.armi.project.controlpc.dto.ControlSubmitResult(true, "ctrl-put-back", "RECEIVED", "accepted", null)
		));

		QuickPutBackResponse response = facade.putBackQuickItem(
			"TAB-05",
			new QuickPutBackRequest(QuickPutBackItemCode.CELL_PHONE, "quick button"),
			createPrincipal("TAB-05")
		);

		assertThat(response.missionId()).isEqualTo(5011L);
		assertThat(response.requestId()).isEqualTo(7001L);
		assertThat(response.chatMessageId()).isEqualTo(11001L);
		assertThat(response.robotId()).isEqualTo("ROBOT-01");
		assertThat(response.itemCode()).isEqualTo(QuickPutBackItemCode.CELL_PHONE);
		assertThat(response.targetItem()).isEqualTo("cell_phone");
		assertThat(response.missionStatus()).isEqualTo("IN_PROGRESS");
		assertThat(response.taskStatus()).isEqualTo("RECEIVED");
		assertThat(response.controlRequestId()).isEqualTo("ctrl-put-back");
		verify(chatMessageService).createUserMessage(7001L, 3001L, 101L, "PUT_BACK CELL_PHONE");
		verify(missionService).createMission(
			7001L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.RETURN_OBJECT_TO_ORIGIN,
			InputType.QUICK_BUTTON
		);
		InOrder realtimeOrder = inOrder(realtimePublisher);
		realtimeOrder.verify(realtimePublisher).publishTabletRequestReceived("TAB-05", 7001L, 3001L, "RECEIVED");
		realtimeOrder.verify(realtimePublisher)
			.publishTabletChatMessageCreated("TAB-05", 3001L, 11001L, "USER", "PUT_BACK CELL_PHONE");
		realtimeOrder.verify(realtimePublisher)
			.publishSessionChatMessage("TAB-05", 3001L, 11001L, "USER", "PUT_BACK CELL_PHONE", null, null,
				chatMessage.getCreatedAt());
		realtimeOrder.verify(realtimePublisher)
			.publishTabletAiResponse("TAB-05", 7001L, 3001L, "PUT_BACK CELL_PHONE accepted.");
		realtimeOrder.verify(realtimePublisher).publishTabletMissionCreated(
			"TAB-05",
			5011L,
			7001L,
			3001L,
			TaskType.ROBOT_ACTION.name(),
			Intent.RETURN_OBJECT_TO_ORIGIN.name(),
			MissionStatus.IN_PROGRESS
		);
		verify(agentPlanClient, never()).call(any());
		verify(agentPlanActionService, never()).execute(any(), any());
	}

	@ParameterizedTest
	@CsvSource({
		"CELL_PHONE,cell_phone",
		"REMOTE_CONTROL,remote_control",
		"CUP,cup",
		"TISSUE,tissue",
		"COMB,comb",
		"DRINKS,drinks",
		"BOTTLES,bottles",
		"ORANGES,oranges"
	})
	@DisplayName("Quick put-back maps itemCode to Control PC target item")
	void putBackQuickItem_mapsItemCodeToTargetItem(
		QuickPutBackItemCode itemCode,
		String expectedTargetItem
	) {
		TabletRequestFacade facade = createFacade();
		Session session = createSession();
		Request newRequest = createRequest();
		ChatMessage chatMessage = createChatMessage(7001L, 3001L, "PUT_BACK " + itemCode.name());
		Mission mission = createQuickPutBackMission(5011L, MissionStatus.RECEIVED);
		Mission readyMission = createQuickPutBackMission(5011L, MissionStatus.READY);
		stubQuickPutBackContext(session, newRequest, chatMessage, mission, readyMission, RobotRuntimeStatus.IDLE);
		when(robotControlDispatchService.dispatchRobotTask(any())).thenReturn(RobotControlDispatchResult.success(
			5011L,
			new com.armi.project.controlpc.dto.ControlSubmitResult(true, "ctrl-put-back", "RECEIVED", "accepted", null)
		));

		facade.putBackQuickItem("TAB-05", new QuickPutBackRequest(itemCode, "quick button"), createPrincipal("TAB-05"));

		ArgumentCaptor<RobotTaskDispatchCommand> dispatchCaptor =
			ArgumentCaptor.forClass(RobotTaskDispatchCommand.class);
		verify(robotControlDispatchService).dispatchRobotTask(dispatchCaptor.capture());
		assertThat(dispatchCaptor.getValue().intent()).isEqualTo(Intent.RETURN_OBJECT_TO_ORIGIN);
		assertThat(dispatchCaptor.getValue().targetObject()).isEqualTo(expectedTargetItem);
		assertThat(dispatchCaptor.getValue().deliveryZone()).isNull();
		assertThat(dispatchCaptor.getValue().timeoutMs()).isEqualTo(120_000);
		assertThat(dispatchCaptor.getValue().maxRetry()).isZero();
	}

	@Test
	@DisplayName("Quick put-back initializes mission and tablet runtime state")
	void putBackQuickItem_initializesRuntimeState() {
		TabletRequestFacade facade = createFacade();
		Session session = createSession();
		Request newRequest = createRequest();
		ChatMessage chatMessage = createChatMessage(7001L, 3001L, "PUT_BACK CELL_PHONE");
		Mission mission = createQuickPutBackMission(5011L, MissionStatus.RECEIVED);
		Mission readyMission = createQuickPutBackMission(5011L, MissionStatus.READY);
		stubQuickPutBackContext(session, newRequest, chatMessage, mission, readyMission, RobotRuntimeStatus.IDLE);
		when(robotControlDispatchService.dispatchRobotTask(any())).thenReturn(RobotControlDispatchResult.success(
			5011L,
			new com.armi.project.controlpc.dto.ControlSubmitResult(true, "ctrl-put-back", "RECEIVED", "accepted", null)
		));

		facade.putBackQuickItem(
			"TAB-05",
			new QuickPutBackRequest(QuickPutBackItemCode.CELL_PHONE, "quick button"),
			createPrincipal("TAB-05")
		);

		ArgumentCaptor<UpdateMissionRuntimeStateCommand> missionRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateMissionRuntimeStateCommand.class);
		verify(missionRuntimeStateStore).update(missionRuntimeCaptor.capture());
		assertThat(missionRuntimeCaptor.getValue().missionId()).isEqualTo(5011L);
		assertThat(missionRuntimeCaptor.getValue().requestId()).isEqualTo(7001L);
		assertThat(missionRuntimeCaptor.getValue().intent()).isEqualTo(Intent.RETURN_OBJECT_TO_ORIGIN);
		assertThat(missionRuntimeCaptor.getValue().requestedTarget()).isEqualTo("cell_phone");
		assertThat(missionRuntimeCaptor.getValue().robotId()).isEqualTo("ROBOT-01");

		ArgumentCaptor<UpdateTabletRuntimeStateCommand> tabletRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateTabletRuntimeStateCommand.class);
		verify(tabletRuntimeStateStore).update(tabletRuntimeCaptor.capture());
		assertThat(tabletRuntimeCaptor.getValue().tabletId()).isEqualTo("TAB-05");
		assertThat(tabletRuntimeCaptor.getValue().missionId()).isEqualTo(5011L);
		assertThat(tabletRuntimeCaptor.getValue().robotId()).isEqualTo("ROBOT-01");
		assertThat(tabletRuntimeCaptor.getValue().hasActiveMission()).isTrue();
		verify(realtimePublisher).publishTabletMissionCreated(
			"TAB-05",
			5011L,
			7001L,
			3001L,
			TaskType.ROBOT_ACTION.name(),
			Intent.RETURN_OBJECT_TO_ORIGIN.name(),
			MissionStatus.IN_PROGRESS
		);
	}

	@ParameterizedTest
	@EnumSource(value = RobotRuntimeStatus.class, names = {"EXECUTING", "RETURNING_HOME", "STOPPED", "ERROR", "OFFLINE", "UNKNOWN"})
	@DisplayName("Quick put-back blocks non-IDLE robot states before creating request")
	void putBackQuickItem_blocksNonIdleRobot(RobotRuntimeStatus robotRuntimeStatus) {
		TabletRequestFacade facade = createFacade();
		stubReturnHomeRuntimeOnly(robotRuntimeStatus);

		assertThatThrownBy(() -> facade.putBackQuickItem(
			"TAB-05",
			new QuickPutBackRequest(QuickPutBackItemCode.CELL_PHONE, "quick button"),
			createPrincipal("TAB-05")
		))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(RequestErrorCode.ACTIVE_DELIVERY_MISSION_CONFLICT));

		verify(requestService, never()).createRequest(any(), any());
		verify(robotControlDispatchService, never()).dispatchRobotTask(any());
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
		when(requestService.hasActiveConversationRequest(3001L)).thenReturn(false);
		when(requestService.createRequest(3001L, 101L)).thenReturn(newRequest);
		when(chatMessageService.createUserMessage(7001L, 3001L, 101L, utterance)).thenReturn(chatMessage);
	}

	private void stubEmergencyStopContext(Session session) {
		when(tabletService.getActiveTablet("TAB-05")).thenReturn(Tablet.create("TAB-05", "HW-TAB-05"));
		when(bedStationService.getHomeContextByTabletId("TAB-05")).thenReturn(createHomeContext());
		when(sessionService.findActiveSession("TAB-05")).thenReturn(Optional.ofNullable(session));
	}

	private void stubReturnHomeRuntimeOnly(RobotRuntimeStatus robotRuntimeStatus) {
		when(tabletService.getActiveTablet("TAB-05")).thenReturn(Tablet.create("TAB-05", "HW-TAB-05"));
		when(bedStationService.getHomeContextByTabletId("TAB-05")).thenReturn(createHomeContext());
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(robotRuntimeStateStore.findByRobotId("ROBOT-01")).thenReturn(Optional.of(new RobotRuntimeState(
			"ROBOT-01",
			robotRuntimeStatus,
			null,
			null,
			null,
			null
		)));
	}

	private void stubReturnHomeContext(
		Session session,
		Request newRequest,
		Mission mission,
		Mission readyMission,
		RobotRuntimeStatus robotRuntimeStatus
	) {
		stubReturnHomeRuntimeOnly(robotRuntimeStatus);
		when(sessionService.getOrCreateSession(101L, "TAB-05", 12L)).thenReturn(session);
		when(requestService.createRequest(3001L, 101L)).thenReturn(newRequest);
		when(missionService.createMission(
			7001L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.RETURN_HOME,
			InputType.QUICK_BUTTON
		)).thenReturn(mission);
		when(missionService.markReady(5010L)).thenReturn(readyMission);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
	}

	private void stubQuickPutBackContext(
		Session session,
		Request newRequest,
		ChatMessage chatMessage,
		Mission mission,
		Mission readyMission,
		RobotRuntimeStatus robotRuntimeStatus
	) {
		stubReturnHomeRuntimeOnly(robotRuntimeStatus);
		when(sessionService.getOrCreateSession(101L, "TAB-05", 12L)).thenReturn(session);
		when(requestService.createRequest(3001L, 101L)).thenReturn(newRequest);
		when(chatMessageService.createUserMessage(7001L, 3001L, 101L, chatMessage.getUserText()))
			.thenReturn(chatMessage);
		when(missionService.createMission(
			7001L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.RETURN_OBJECT_TO_ORIGIN,
			InputType.QUICK_BUTTON
		)).thenReturn(mission);
		when(missionService.markReady(5011L)).thenReturn(readyMission);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
	}

	private void assertReturnHomeAllowed(RobotRuntimeStatus robotRuntimeStatus) {
		TabletRequestFacade facade = createFacade();
		Session session = createSession();
		Request newRequest = createRequest();
		Mission mission = createReturnHomeMission(5010L, MissionStatus.RECEIVED);
		Mission readyMission = createReturnHomeMission(5010L, MissionStatus.READY);
		stubReturnHomeContext(session, newRequest, mission, readyMission, robotRuntimeStatus);
		when(robotControlDispatchService.dispatchRobotTask(any())).thenReturn(RobotControlDispatchResult.success(
			5010L,
			new com.armi.project.controlpc.dto.ControlSubmitResult(true, "ctrl-home", "RECEIVED", "accepted", null)
		));

		ReturnHomeResponse response = facade.returnHome("TAB-05", null, createPrincipal("TAB-05"));

		ArgumentCaptor<RobotTaskDispatchCommand> dispatchCaptor =
			ArgumentCaptor.forClass(RobotTaskDispatchCommand.class);
		assertThat(response.missionId()).isEqualTo(5010L);
		verify(robotControlDispatchService).dispatchRobotTask(dispatchCaptor.capture());
		assertThat(dispatchCaptor.getValue().intent()).isEqualTo(Intent.RETURN_HOME);
		assertThat(dispatchCaptor.getValue().targetObject()).isNull();
		assertThat(dispatchCaptor.getValue().deliveryZone()).isNull();
		assertThat(dispatchCaptor.getValue().timeoutMs())
			.isEqualTo(RobotControlDispatchService.RETURN_HOME_TIMEOUT_SEC * 1000);
		assertThat(dispatchCaptor.getValue().maxRetry())
			.isEqualTo(RobotControlDispatchService.RETURN_HOME_MAX_RETRIES);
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

	private void stubAiResponse(ChatMessage chatMessage, AgentPlanResponse.AgentPlanData data) {
		when(chatMessageService.respondToMessage(chatMessage, data.responseText(), data.intent(), data.taskType()))
			.thenAnswer(invocation -> {
				chatMessage.respond(data.responseText(), data.intent(), data.taskType());
				return chatMessage;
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
			robotControlDispatchService,
			realtimePublisher,
			tabletRuntimeStateStoreProvider,
			missionRuntimeStateStoreProvider,
			robotRuntimeStateStoreProvider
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

	private Mission createMission(Long missionId, MissionStatus status) {
		Mission mission = Mission.create(7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		setField(mission, "missionId", missionId);
		setField(mission, "missionStatus", status);
		return mission;
	}

	private Mission createReturnHomeMission(Long missionId, MissionStatus status) {
		Mission mission = Mission.create(
			7001L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.RETURN_HOME,
			InputType.QUICK_BUTTON
		);
		setField(mission, "missionId", missionId);
		setField(mission, "missionStatus", status);
		return mission;
	}

	private Mission createQuickPutBackMission(Long missionId, MissionStatus status) {
		Mission mission = Mission.create(
			7001L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.RETURN_OBJECT_TO_ORIGIN,
			InputType.QUICK_BUTTON
		);
		setField(mission, "missionId", missionId);
		setField(mission, "missionStatus", status);
		return mission;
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

	private AgentPlanResponse createConfirmationAgentPlanResponse() {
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
				true,
				"어떤 음료를 원하시나요?",
				"어떤 음료를 원하시나요?",
				List.of(),
				new AgentPlanResponse.AgentPlanPayload(null, null, null, null, null),
				new AgentPlanResponse.AgentPlanLoopMeta(1, List.of(), "confirmation", 10L),
				null
			),
			null
		);
	}

	private JwtAuthenticationPrincipal createPrincipal(String tabletId) {
		return new JwtAuthenticationPrincipal(tabletId, TokenType.TABLET, tabletId, 101L, 12L, null, null, null, null);
	}
}
