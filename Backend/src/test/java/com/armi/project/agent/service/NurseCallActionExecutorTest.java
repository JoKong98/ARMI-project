package com.armi.project.agent.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.List;
import java.util.Map;
import java.util.Optional;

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
import com.armi.project.agent.dto.response.AgentPlanResponse.NurseCallPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.dto.response.AgentPlanResponse.RetryPolicy;
import com.armi.project.agent.dto.response.AgentPlanResponse.Urgency;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;

@ExtendWith(MockitoExtension.class)
class NurseCallActionExecutorTest {

	@Mock
	private MissionService missionService;

	@Mock
	private NurseCallService nurseCallService;

	@Test
	@DisplayName("TRIGGER_NURSE_CALL action creates nurse call from Agent payload")
	void execute_success() {
		NurseCallActionExecutor executor = new NurseCallActionExecutor(missionService, nurseCallService);
		Request request = createAiProcessingRequest();
		Mission mission = createMission(5008L);
		NurseCall nurseCall = createNurseCall(9001L, mission.getMissionId(), 101L, NurseCallPriority.HIGH);

		when(nurseCallService.hasActiveNurseCall(101L)).thenReturn(false);
		when(missionService.findMissionByRequestId(7001L)).thenReturn(Optional.of(mission));
		when(nurseCallService.createNurseCall(5008L, 101L, NurseCallPriority.HIGH)).thenReturn(nurseCall);

		AgentPlanActionExecutionResult result = executor.execute(
			createData(createNurseCallPayload(Urgency.HIGH)),
			createAction(),
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		);

		assertThat(result.success()).isTrue();
		assertThat(result.actionType()).isEqualTo(ActionType.TRIGGER_NURSE_CALL);
		assertThat(result.resultRefId()).isEqualTo("9001");
		verify(nurseCallService).createNurseCall(5008L, 101L, NurseCallPriority.HIGH);
	}

	@Test
	@DisplayName("TRIGGER_NURSE_CALL action returns failure when active nurse call exists")
	void execute_alreadyActive_returnsFailure() {
		NurseCallActionExecutor executor = new NurseCallActionExecutor(missionService, nurseCallService);
		Request request = createAiProcessingRequest();

		when(nurseCallService.hasActiveNurseCall(101L)).thenReturn(true);

		AgentPlanActionExecutionResult result = executor.execute(
			createData(createNurseCallPayload(Urgency.EMERGENCY)),
			createAction(),
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		);

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo("NURSE_CALL_ALREADY_ACTIVE");
		verify(missionService, never()).findMissionByRequestId(7001L);
		verify(nurseCallService, never()).createNurseCall(
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any()
		);
	}

	@Test
	@DisplayName("TRIGGER_NURSE_CALL action throws exception when payload is invalid")
	void execute_invalidPayload_throwsException() {
		NurseCallActionExecutor executor = new NurseCallActionExecutor(missionService, nurseCallService);
		Request request = createAiProcessingRequest();
		NurseCallPayload payload = new NurseCallPayload(
			TaskType.NURSE_CALL,
			Intent.CALL_NURSE,
			"NURSE_CALL",
			"help",
			null,
			"help",
			101L,
			3001L,
			7001L,
			Map.of()
		);

		assertThatThrownBy(() -> executor.execute(
			createData(payload),
			createAction(),
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		)).isInstanceOf(AgentClientException.class);
	}

	private AgentPlanData createData(NurseCallPayload payload) {
		return new AgentPlanData(
			7001L,
			"request-7001",
			3001L,
			101L,
			AgentState.SUCCESS,
			TaskType.NURSE_CALL,
			Intent.CALL_NURSE,
			0.94,
			Urgency.HIGH,
			"Patient needs nurse call.",
			false,
			false,
			null,
			"I will call a nurse.",
			List.of(createAction()),
			new AgentPlanPayload(null, null, null, payload, null),
			new AgentPlanLoopMeta(1, List.of(), "done", 10L),
			null
		);
	}

	private AgentPlanAction createAction() {
		return new AgentPlanAction(
			"ACT-NURSE-001",
			ActionType.TRIGGER_NURSE_CALL,
			ActionCategory.EVENT,
			ExecutionMode.SYNC,
			PayloadRef.nurseCallPayload,
			true,
			3000,
			new RetryPolicy(true, 1),
			"7001:TRIGGER_NURSE_CALL",
			true
		);
	}

	private NurseCallPayload createNurseCallPayload(Urgency urgency) {
		return new NurseCallPayload(
			TaskType.NURSE_CALL,
			Intent.CALL_NURSE,
			"NURSE_CALL",
			"help",
			urgency,
			"please call a nurse",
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

	private Mission createMission(Long missionId) {
		Mission mission = Mission.create(7001L, 3001L, TaskType.NURSE_CALL, Intent.CALL_NURSE, InputType.VOICE);
		setField(mission, "missionId", missionId);
		return mission;
	}

	private NurseCall createNurseCall(
		Long nurseCallId,
		Long missionId,
		Long patientId,
		NurseCallPriority priority
	) {
		NurseCall nurseCall = NurseCall.create(missionId, patientId, priority);
		setField(nurseCall, "nurseCallId", nurseCallId);
		return nurseCall;
	}
}
