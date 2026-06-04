package com.armi.project.agent.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.List;
import java.util.Map;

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
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.request.service.RequestService;

@ExtendWith(MockitoExtension.class)
class SaveRequestMissionActionExecutorTest {

	@Mock
	private RequestService requestService;

	@Mock
	private MissionService missionService;

	@Test
	@DisplayName("SAVE_REQUEST_MISSION 실행 후 markReady가 호출되고 missionId를 resultRefId로 반환한다")
	void execute_success_markReadyCalledAndReturnsMissionId() {
		SaveRequestMissionActionExecutor executor = new SaveRequestMissionActionExecutor(requestService, missionService);
		Mission mission = createMission(5001L);
		Request request = createRequest();
		AgentPlanActionExecutionContext context = new AgentPlanActionExecutionContext(request, InputType.VOICE);

		when(missionService.createMission(
			7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE
		)).thenReturn(mission);
		when(missionService.markReady(5001L)).thenReturn(mission);
		when(requestService.changeStatus(any(), any())).thenReturn(request);

		AgentPlanActionExecutionResult result = executor.execute(createData(), createAction(), context);

		assertThat(result.success()).isTrue();
		assertThat(result.actionType()).isEqualTo(ActionType.SAVE_REQUEST_MISSION);
		assertThat(result.resultRefId()).isEqualTo("5001");
		verify(missionService).markReady(5001L);
	}

	@Test
	@DisplayName("payloadRef가 올바르지 않으면 AgentClientException이 발생한다")
	void execute_wrongPayloadRef_throwsException() {
		SaveRequestMissionActionExecutor executor = new SaveRequestMissionActionExecutor(requestService, missionService);
		AgentPlanActionExecutionContext context = new AgentPlanActionExecutionContext(createRequest(), InputType.VOICE);
		AgentPlanAction wrongAction = new AgentPlanAction(
			"ACT-SAVE-001",
			ActionType.SAVE_REQUEST_MISSION,
			ActionCategory.SAVE,
			ExecutionMode.SYNC,
			PayloadRef.robotTaskPayload,
			true,
			3000,
			new RetryPolicy(false, 0),
			"7001:SAVE_REQUEST_MISSION",
			true
		);

		assertThatThrownBy(() -> executor.execute(createData(), wrongAction, context))
			.isInstanceOf(AgentClientException.class);
	}

	@Test
	@DisplayName("SAVE_REQUEST_MISSION returns failure when active delivery mission exists")
	void execute_activeDeliveryMission_returnsFailure() {
		SaveRequestMissionActionExecutor executor = new SaveRequestMissionActionExecutor(requestService, missionService);
		AgentPlanActionExecutionContext context = new AgentPlanActionExecutionContext(createRequest(), InputType.VOICE);
		when(missionService.hasActiveDeliveryMission(3001L)).thenReturn(true);

		AgentPlanActionExecutionResult result = executor.execute(createData(), createAction(), context);

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo("ACTIVE_DELIVERY_MISSION_CONFLICT");
		verify(missionService, never()).createMission(any(), any(), any(), any(), any());
	}

	@Test
	@DisplayName("payload가 null이면 AgentClientException이 발생한다")
	void execute_nullPayload_throwsException() {
		SaveRequestMissionActionExecutor executor = new SaveRequestMissionActionExecutor(requestService, missionService);
		AgentPlanActionExecutionContext context = new AgentPlanActionExecutionContext(createRequest(), InputType.VOICE);
		AgentPlanData dataWithNullPayload = new AgentPlanData(
			7001L, "trace-001", 3001L, 101L,
			AgentState.SUCCESS, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT,
			0.95, Urgency.NORMAL, "배달 요청",
			false, false, null, "배달하겠습니다.",
			List.of(createAction()),
			new AgentPlanPayload(null, null, null, null, null),
			new AgentPlanLoopMeta(1, List.of(), "done", 10L),
			null
		);

		assertThatThrownBy(() -> executor.execute(dataWithNullPayload, createAction(), context))
			.isInstanceOf(AgentClientException.class);
	}

	private AgentPlanData createData() {
		return new AgentPlanData(
			7001L, "trace-001", 3001L, 101L,
			AgentState.SUCCESS, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT,
			0.95, Urgency.NORMAL, "배달 요청",
			false, false, null, "배달하겠습니다.",
			List.of(createAction()),
			new AgentPlanPayload(null, createRequestRecordPayload(), null, null, null),
			new AgentPlanLoopMeta(1, List.of(), "done", 10L),
			null
		);
	}

	private AgentPlanAction createAction() {
		return new AgentPlanAction(
			"ACT-SAVE-001",
			ActionType.SAVE_REQUEST_MISSION,
			ActionCategory.SAVE,
			ExecutionMode.SYNC,
			PayloadRef.requestRecordPayload,
			true,
			3000,
			new RetryPolicy(false, 0),
			"7001:SAVE_REQUEST_MISSION",
			true
		);
	}

	private RequestRecordPayload createRequestRecordPayload() {
		return new RequestRecordPayload(
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			"ROBOT_DELIVERY",
			"핸드폰 가져다줘",
			"핸드폰",
			Urgency.NORMAL,
			101L,
			3001L,
			7001L,
			Map.of()
		);
	}

	private Mission createMission(Long missionId) {
		Mission mission = Mission.create(7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		setField(mission, "missionId", missionId);
		return mission;
	}

	private Request createRequest() {
		Request request = Request.create(3001L, 101L);
		setField(request, "requestId", 7001L);
		request.changeStatus(RequestStatus.AI_PROCESSING);
		return request;
	}
}
