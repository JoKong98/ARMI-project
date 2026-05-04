package com.armi.project.agent.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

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
import com.armi.project.agent.dto.response.AgentPlanResponse.RobotTaskPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.StaffPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.SystemControlPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.Urgency;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;
import com.armi.project.domain.patientinquiry.service.PatientInquiryService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;

class AgentPlanActionLinkedExecutorTest {

	@Test
	@DisplayName("Router routes robot control, nurse call, and staff message executors")
	void router_routesLinkedActionExecutors() {
		MissionService missionService = mock(MissionService.class);
		NurseCallService nurseCallService = mock(NurseCallService.class);
		PatientInquiryService patientInquiryService = mock(PatientInquiryService.class);
		when(nurseCallService.hasActiveNurseCall(101L)).thenReturn(false);
		when(missionService.findMissionByRequestId(7001L)).thenReturn(Optional.of(createMission()));
		when(nurseCallService.createNurseCall(5008L, 101L, NurseCallPriority.NORMAL))
			.thenReturn(createNurseCall());
		when(patientInquiryService.createPatientInquiry(
			5008L,
			101L,
			"I have a question.",
			"I have a question.",
			InquiryCategory.PATIENT_QUESTION
		)).thenReturn(createPatientInquiry());

		AgentPlanActionRouter router = new AgentPlanActionRouter(List.of(
			new RobotControlActionExecutor(),
			new StaffMessageActionExecutor(missionService, patientInquiryService),
			new NurseCallActionExecutor(missionService, nurseCallService)
		));

		assertThat(router.route(
			createData(createPayload()),
			createAction(ActionType.INVOKE_CONTROL_PC, ActionCategory.COMMAND, PayloadRef.robotTaskPayload),
			null
		).errorCode()).isEqualTo("CONTROL_PC_EXECUTOR_NOT_CONNECTED");
		assertThat(router.route(
			createData(createPayload()),
			createAction(ActionType.SAVE_STAFF_MESSAGE, ActionCategory.SAVE, PayloadRef.staffPayload),
			createContext()
		).success()).isTrue();
		assertThat(router.route(
			createData(createPayload()),
			createAction(ActionType.TRIGGER_NURSE_CALL, ActionCategory.EVENT, PayloadRef.nurseCallPayload),
			createContext()
		).success()).isTrue();
	}

	@Test
	@DisplayName("Robot control executor accepts systemControlPayload")
	void robotControlExecutor_acceptsSystemControlPayload() {
		AgentPlanActionRouter router = new AgentPlanActionRouter(List.of(new RobotControlActionExecutor()));

		AgentPlanActionExecutionResult result = router.route(
			createData(createPayload()),
			createAction(ActionType.INVOKE_CONTROL_PC, ActionCategory.COMMAND, PayloadRef.systemControlPayload),
			null
		);

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo("CONTROL_PC_EXECUTOR_NOT_CONNECTED");
	}

	private AgentPlanData createData(AgentPlanPayload payload) {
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
			"test problem",
			false,
			false,
			null,
			"test response",
			List.of(),
			payload,
			new AgentPlanLoopMeta(1, List.of(), "done", 10L),
			null
		);
	}

	private AgentPlanPayload createPayload() {
		return new AgentPlanPayload(
			new RobotTaskPayload(
				TaskType.ROBOT_ACTION,
				Intent.DELIVER_OBJECT,
				"water",
				null,
				null,
				Urgency.NORMAL,
				101L,
				3001L,
				7001L,
				Map.of()
			),
			null,
			new StaffPayload(
				TaskType.STAFF_MESSAGE,
				Intent.SAVE_STAFF_MESSAGE,
				"PATIENT_QUESTION",
				"PATIENT_QUESTION",
				"I have a question.",
				"I have a question.",
				null,
				Urgency.NORMAL,
				"I have a question.",
				"NURSE",
				101L,
				3001L,
				7001L,
				Map.of()
			),
			new NurseCallPayload(
				TaskType.NURSE_CALL,
				Intent.CALL_NURSE,
				"NURSE_CALL",
				"help",
				Urgency.NORMAL,
				"please call a nurse",
				101L,
				3001L,
				7001L,
				Map.of()
			),
			new SystemControlPayload(
				TaskType.SYSTEM_CONTROL,
				Intent.EMERGENCY_STOP,
				"EMERGENCY_STOP",
				"emergency stop",
				Urgency.EMERGENCY,
				"stop",
				101L,
				3001L,
				7001L,
				Map.of()
			)
		);
	}

	private AgentPlanAction createAction(ActionType actionType, ActionCategory actionCategory, PayloadRef payloadRef) {
		return new AgentPlanAction(
			"ACT-001",
			actionType,
			actionCategory,
			ExecutionMode.SYNC,
			payloadRef,
			true,
			3000,
			new RetryPolicy(true, 1),
			"7001:" + actionType.name(),
			true
		);
	}

	private AgentPlanActionExecutionContext createContext() {
		Request request = Request.create(3001L, 101L);
		setField(request, "requestId", 7001L);
		request.changeStatus(RequestStatus.AI_PROCESSING);
		return new AgentPlanActionExecutionContext(request, InputType.VOICE);
	}

	private Mission createMission() {
		Mission mission = Mission.create(7001L, 3001L, TaskType.NURSE_CALL, Intent.CALL_NURSE, InputType.VOICE);
		setField(mission, "missionId", 5008L);
		return mission;
	}

	private NurseCall createNurseCall() {
		NurseCall nurseCall = NurseCall.create(5008L, 101L, NurseCallPriority.NORMAL);
		setField(nurseCall, "nurseCallId", 9001L);
		return nurseCall;
	}

	private PatientInquiry createPatientInquiry() {
		PatientInquiry patientInquiry = PatientInquiry.create(
			5008L,
			101L,
			"I have a question.",
			"I have a question.",
			InquiryCategory.PATIENT_QUESTION
		);
		setField(patientInquiry, "patientInquiryId", 3001L);
		return patientInquiry;
	}
}
