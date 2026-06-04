package com.armi.project.agent.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionCategory;
import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanLoopMeta;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentState;
import com.armi.project.agent.dto.response.AgentPlanResponse.ExecutionMode;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.dto.response.AgentPlanResponse.RequestRecordPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.RetryPolicy;
import com.armi.project.agent.dto.response.AgentPlanResponse.Urgency;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.request.service.RequestService;

@ExtendWith(MockitoExtension.class)
class AgentPlanActionServiceTest {

	@Mock
	private RequestService requestService;

	@Mock
	private MissionService missionService;

	private AgentPlanActionService agentPlanActionService;

	@BeforeEach
	void setUp() {
		SaveRequestMissionActionExecutor executor = new SaveRequestMissionActionExecutor(requestService, missionService);
		AgentPlanActionRouter router = new AgentPlanActionRouter(List.of(executor));
		agentPlanActionService = new AgentPlanActionService(router);
	}

	@Test
	@DisplayName("Executes SAVE_REQUEST_MISSION from requestRecordPayload")
	void executeSaveRequestMission_success() {
		Request request = createAiProcessingRequest();
		AgentPlanData data = createData(
			createSaveRequestMissionAction(PayloadRef.requestRecordPayload),
			createRequestRecordPayload()
		);

		stubMissionCreation(request);

		agentPlanActionService.executeSaveRequestMission(
			data,
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		);

		verifyMissionCreated();
		verify(requestService).changeStatus(request, RequestStatus.PARSED);
		verify(requestService).changeStatus(request, RequestStatus.ACTION_PLANNED);
	}

	@Test
	@DisplayName("Executes all ActionPlan items and accumulates results in context")
	void execute_routesAllActionsAndReturnsResults() {
		Request request = createAiProcessingRequest();
		AgentPlanActionExecutionContext context = new AgentPlanActionExecutionContext(request, InputType.VOICE);
		AgentPlanData data = createData(
			createSaveRequestMissionAction(PayloadRef.requestRecordPayload),
			createRequestRecordPayload()
		);

		stubMissionCreation(request);

		List<AgentPlanActionExecutionResult> results = agentPlanActionService.execute(data, context);

		assertThat(results).hasSize(1);
		assertThat(results.get(0).success()).isTrue();
		assertThat(results.get(0).actionType()).isEqualTo(ActionType.SAVE_REQUEST_MISSION);
		assertThat(context.findLatestSuccessfulResult(ActionType.SAVE_REQUEST_MISSION)).contains(results.get(0));
		verifyMissionCreated();
	}

	@Test
	@DisplayName("Throws AgentClientException when required action returns failure")
	void execute_requiredActionFailure_throwsException() {
		AgentPlanActionRouter router = new AgentPlanActionRouter(List.of(new FailureActionExecutor()));
		AgentPlanActionService service = new AgentPlanActionService(router);
		Request request = createAiProcessingRequest();
		AgentPlanData data = createData(
			createAction(ActionType.INVOKE_CONTROL_PC, PayloadRef.robotTaskPayload),
			createRequestRecordPayload()
		);

		assertThatThrownBy(() -> service.execute(
			data,
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		))
			.isInstanceOf(AgentClientException.class)
			.hasMessageContaining("errorCode=CONTROL_PC_EXECUTOR_NOT_CONNECTED")
			.hasMessageContaining("message=Control PC executor is not connected.");
	}

	@Test
	@DisplayName("Does nothing when SAVE_REQUEST_MISSION action is absent")
	void executeSaveRequestMission_noAction_noop() {
		Request request = createAiProcessingRequest();
		AgentPlanData data = createData(
			createAction(ActionType.INVOKE_CONTROL_PC, PayloadRef.robotTaskPayload),
			createRequestRecordPayload()
		);

		agentPlanActionService.executeSaveRequestMission(
			data,
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		);

		verify(missionService, never()).createMission(
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any()
		);
		verify(requestService, never()).changeStatus(org.mockito.ArgumentMatchers.any(), org.mockito.ArgumentMatchers.any());
	}

	@Test
	@DisplayName("Throws exception when SAVE_REQUEST_MISSION payloadRef is invalid")
	void executeSaveRequestMission_invalidPayloadRef() {
		Request request = createAiProcessingRequest();
		AgentPlanData data = createData(
			createSaveRequestMissionAction(PayloadRef.robotTaskPayload),
			createRequestRecordPayload()
		);

		assertThatThrownBy(() -> agentPlanActionService.executeSaveRequestMission(
			data,
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		)).isInstanceOf(AgentClientException.class);
	}

	@Test
	@DisplayName("Throws exception when requestRecordPayload is missing")
	void executeSaveRequestMission_missingPayload() {
		Request request = createAiProcessingRequest();
		AgentPlanData data = createData(
			createSaveRequestMissionAction(PayloadRef.requestRecordPayload),
			null
		);

		assertThatThrownBy(() -> agentPlanActionService.executeSaveRequestMission(
			data,
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		)).isInstanceOf(AgentClientException.class);
	}

	@Test
	@DisplayName("Throws exception when requestRecordPayload misses required field")
	void executeSaveRequestMission_missingRequiredPayloadField() {
		Request request = createAiProcessingRequest();
		RequestRecordPayload payload = new RequestRecordPayload(
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			null,
			"bring water",
			"water",
			Urgency.NORMAL,
			101L,
			3001L,
			7001L,
			Map.of()
		);
		AgentPlanData data = createData(
			createSaveRequestMissionAction(PayloadRef.requestRecordPayload),
			payload
		);

		assertThatThrownBy(() -> agentPlanActionService.executeSaveRequestMission(
			data,
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		)).isInstanceOf(AgentClientException.class);
	}

	private void stubMissionCreation(Request request) {
		when(requestService.changeStatus(request, RequestStatus.PARSED)).thenAnswer(invocation -> {
			request.changeStatus(RequestStatus.PARSED);
			return request;
		});
		when(requestService.changeStatus(request, RequestStatus.ACTION_PLANNED)).thenAnswer(invocation -> {
			request.changeStatus(RequestStatus.ACTION_PLANNED);
			return request;
		});
		when(missionService.createMission(
			7001L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			InputType.VOICE
		)).thenReturn(createMission());
	}

	private void verifyMissionCreated() {
		verify(missionService).createMission(
			7001L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			InputType.VOICE
		);
	}

	private AgentPlanData createData(AgentPlanAction action, RequestRecordPayload payload) {
		return new AgentPlanData(
			7001L,
			"request-7001",
			3001L,
			101L,
			AgentState.SUCCESS,
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			0.94,
			Urgency.NORMAL,
			"Patient asked for water.",
			false,
			false,
			null,
			"I will bring water.",
			List.of(action),
			new AgentPlanPayload(null, payload, null, null, null),
			new AgentPlanLoopMeta(1, List.of(), "done", 10L),
			null
		);
	}

	private AgentPlanAction createSaveRequestMissionAction(PayloadRef payloadRef) {
		return createAction(ActionType.SAVE_REQUEST_MISSION, payloadRef);
	}

	private AgentPlanAction createAction(ActionType actionType, PayloadRef payloadRef) {
		return new AgentPlanAction(
			"ACT-001",
			actionType,
			ActionCategory.SAVE,
			ExecutionMode.SYNC,
			payloadRef,
			true,
			3000,
			new RetryPolicy(true, 1),
			"7001:" + actionType.name(),
			true
		);
	}

	private RequestRecordPayload createRequestRecordPayload() {
		return new RequestRecordPayload(
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			"DELIVER_OBJECT",
			"bring water",
			"water",
			Urgency.NORMAL,
			101L,
			3001L,
			7001L,
			Map.of()
		);
	}

	private Request createAiProcessingRequest() {
		Request request = Request.create(3001L, 101L);
		setField(request, "requestId", 7001L);
		request.changeStatus(RequestStatus.AI_PROCESSING);
		return request;
	}

	private Mission createMission() {
		Mission mission = Mission.create(7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		setField(mission, "missionId", 9001L);
		return mission;
	}

	private static class FailureActionExecutor implements AgentPlanActionExecutor {

		@Override
		public ActionType actionType() {
			return ActionType.INVOKE_CONTROL_PC;
		}

		@Override
		public PayloadRef payloadRef() {
			return PayloadRef.robotTaskPayload;
		}

		@Override
		public AgentPlanActionExecutionResult execute(
			AgentPlanData data,
			AgentPlanAction action,
			AgentPlanActionExecutionContext context
		) {
			return AgentPlanActionExecutionResult.failure(
				action.actionId(),
				action.actionType(),
				"CONTROL_PC_EXECUTOR_NOT_CONNECTED",
				"Control PC executor is not connected."
			);
		}
	}
}
