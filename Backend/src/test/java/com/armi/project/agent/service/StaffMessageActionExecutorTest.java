package com.armi.project.agent.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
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
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.dto.response.AgentPlanResponse.RetryPolicy;
import com.armi.project.agent.dto.response.AgentPlanResponse.StaffPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.Urgency;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;
import com.armi.project.domain.patientinquiry.service.PatientInquiryService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;

@ExtendWith(MockitoExtension.class)
class StaffMessageActionExecutorTest {

	@Mock
	private MissionService missionService;

	@Mock
	private PatientInquiryService patientInquiryService;

	@Test
	@DisplayName("SAVE_STAFF_MESSAGE action creates patient inquiry from Agent payload")
	void execute_success() {
		StaffMessageActionExecutor executor = new StaffMessageActionExecutor(missionService, patientInquiryService);
		Request request = createAiProcessingRequest();
		Mission mission = createMission(5008L);
		PatientInquiry patientInquiry = createPatientInquiry(3001L, mission.getMissionId());

		when(missionService.findMissionByRequestId(7001L)).thenReturn(Optional.of(mission));
		when(patientInquiryService.createPatientInquiry(
			5008L,
			101L,
			"I have a question.",
			"I have a question.",
			InquiryCategory.PATIENT_QUESTION
		)).thenReturn(patientInquiry);

		AgentPlanActionExecutionResult result = executor.execute(
			createData(createStaffPayload("PATIENT_QUESTION", "I have a question.")),
			createAction(),
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		);

		assertThat(result.success()).isTrue();
		assertThat(result.actionType()).isEqualTo(ActionType.SAVE_STAFF_MESSAGE);
		assertThat(result.resultRefId()).isEqualTo("3001");
		verify(patientInquiryService).createPatientInquiry(
			5008L,
			101L,
			"I have a question.",
			"I have a question.",
			InquiryCategory.PATIENT_QUESTION
		);
	}

	@Test
	@DisplayName("SAVE_STAFF_MESSAGE action throws exception when category is invalid")
	void execute_invalidCategory_throwsException() {
		StaffMessageActionExecutor executor = new StaffMessageActionExecutor(missionService, patientInquiryService);
		Request request = createAiProcessingRequest();
		Mission mission = createMission(5008L);

		when(missionService.findMissionByRequestId(7001L)).thenReturn(Optional.of(mission));

		assertThatThrownBy(() -> executor.execute(
			createData(createStaffPayload("UNKNOWN", "I have a question.")),
			createAction(),
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		)).isInstanceOf(AgentClientException.class);
	}

	@Test
	@DisplayName("SAVE_STAFF_MESSAGE action throws exception when payload is invalid")
	void execute_invalidPayload_throwsException() {
		StaffMessageActionExecutor executor = new StaffMessageActionExecutor(missionService, patientInquiryService);
		Request request = createAiProcessingRequest();

		assertThatThrownBy(() -> executor.execute(
			createData(createStaffPayload("PATIENT_QUESTION", " ")),
			createAction(),
			new AgentPlanActionExecutionContext(request, InputType.VOICE)
		)).isInstanceOf(AgentClientException.class);
	}

	private AgentPlanData createData(StaffPayload payload) {
		return new AgentPlanData(
			7001L,
			"request-7001",
			3001L,
			101L,
			AgentState.SUCCESS,
			TaskType.STAFF_MESSAGE,
			Intent.SAVE_STAFF_MESSAGE,
			0.94,
			Urgency.NORMAL,
			"Patient has a staff message.",
			false,
			false,
			null,
			"I will pass it to staff.",
			List.of(createAction()),
			new AgentPlanPayload(null, null, payload, null, null),
			new AgentPlanLoopMeta(1, List.of(), "done", 10L),
			null
		);
	}

	private AgentPlanAction createAction() {
		return new AgentPlanAction(
			"ACT-STAFF-001",
			ActionType.SAVE_STAFF_MESSAGE,
			ActionCategory.SAVE,
			ExecutionMode.SYNC,
			PayloadRef.staffPayload,
			true,
			3000,
			new RetryPolicy(true, 1),
			"7001:SAVE_STAFF_MESSAGE",
			true
		);
	}

	private StaffPayload createStaffPayload(String category, String content) {
		return new StaffPayload(
			TaskType.STAFF_MESSAGE,
			Intent.SAVE_STAFF_MESSAGE,
			category,
			category,
			"I have a question.",
			content,
			null,
			Urgency.NORMAL,
			"I have a question.",
			"NURSE",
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
		Mission mission = Mission.create(7001L, 3001L, TaskType.STAFF_MESSAGE, Intent.SAVE_STAFF_MESSAGE, InputType.VOICE);
		setField(mission, "missionId", missionId);
		return mission;
	}

	private PatientInquiry createPatientInquiry(Long patientInquiryId, Long missionId) {
		PatientInquiry patientInquiry = PatientInquiry.create(
			missionId,
			101L,
			"I have a question.",
			"I have a question.",
			InquiryCategory.PATIENT_QUESTION
		);
		setField(patientInquiry, "patientInquiryId", patientInquiryId);
		return patientInquiry;
	}
}
