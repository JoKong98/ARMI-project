package com.armi.project.agent.service;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.agent.dto.response.AgentPlanResponse;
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

	private SaveRequestMissionActionExecutor saveRequestMissionActionExecutor;

	private AgentPlanActionRouter agentPlanActionRouter;

	private AgentPlanActionService agentPlanActionService;

	@org.junit.jupiter.api.BeforeEach
	void setUp() {
		saveRequestMissionActionExecutor = new SaveRequestMissionActionExecutor(requestService, missionService);
		agentPlanActionRouter = new AgentPlanActionRouter(List.of(saveRequestMissionActionExecutor));
		agentPlanActionService = new AgentPlanActionService(agentPlanActionRouter);
	}

	@Test
	@DisplayName("SAVE_REQUEST_MISSION action을 requestRecordPayload 기반으로 실행한다")
	void executeSaveRequestMission_success() {
		Request request = createAiProcessingRequest();
		AgentPlanData data = createData(
			createSaveRequestMissionAction(PayloadRef.requestRecordPayload),
			createRequestRecordPayload()
		);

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

		agentPlanActionService.executeSaveRequestMission(
			data,
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		);

		verify(missionService).createMission(
			7001L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			InputType.VOICE
		);
		verify(requestService).changeStatus(request, RequestStatus.PARSED);
		verify(requestService).changeStatus(request, RequestStatus.ACTION_PLANNED);
	}

	@Test
	@DisplayName("ActionPlan 전체 실행은 Router를 통해 순서대로 실행 결과를 반환한다")
	void execute_routesAllActionsAndReturnsResults() {
		Request request = createAiProcessingRequest();
		AgentPlanData data = createData(
			createSaveRequestMissionAction(PayloadRef.requestRecordPayload),
			createRequestRecordPayload()
		);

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

		List<AgentPlanActionExecutionResult> results = agentPlanActionService.execute(
			data,
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		);

		assertThat(results).hasSize(1);
		assertThat(results.get(0).success()).isTrue();
		assertThat(results.get(0).actionType()).isEqualTo(ActionType.SAVE_REQUEST_MISSION);
		verify(missionService).createMission(
			7001L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			InputType.VOICE
		);
	}

	@Test
	@DisplayName("SAVE_REQUEST_MISSION action이 없으면 실행하지 않는다")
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
	@DisplayName("SAVE_REQUEST_MISSION action의 payloadRef가 requestRecordPayload가 아니면 예외가 발생한다")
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
	@DisplayName("requestRecordPayload가 없으면 예외가 발생한다")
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
	@DisplayName("requestRecordPayload 필수 필드가 없으면 예외가 발생한다")
	void executeSaveRequestMission_missingRequiredPayloadField() {
		Request request = createAiProcessingRequest();
		RequestRecordPayload payload = new RequestRecordPayload(
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			null,
			"물 말고 주스",
			"주스",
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
			"환자가 기존 물 요청을 주스로 변경해 달라고 요청했다.",
			false,
			false,
			null,
			"알겠습니다. 물 대신 주스를 가져다드릴게요.",
			List.of(action),
			new AgentPlanPayload(null, payload, null, null, null),
			new AgentPlanLoopMeta(1, List.of(), "테스트", 10L),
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
			"물 말고 주스",
			"주스",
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
}
