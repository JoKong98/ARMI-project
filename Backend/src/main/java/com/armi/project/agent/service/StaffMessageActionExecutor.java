package com.armi.project.agent.service;

import org.springframework.stereotype.Component;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.dto.response.AgentPlanResponse.StaffPayload;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;
import com.armi.project.domain.patientinquiry.service.PatientInquiryService;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class StaffMessageActionExecutor implements AgentPlanActionExecutor {

	private final MissionService missionService;
	private final PatientInquiryService patientInquiryService;

	@Override
	public ActionType actionType() {
		return ActionType.SAVE_STAFF_MESSAGE;
	}

	@Override
	public PayloadRef payloadRef() {
		return PayloadRef.staffPayload;
	}

	@Override
	public AgentPlanActionExecutionResult execute(
		AgentPlanData data,
		AgentPlanAction action,
		AgentPlanActionExecutionContext context
	) {
		StaffPayload payload = validatePayload(data, action, context);
		Mission mission = missionService.findMissionByRequestId(payload.requestId())
			.orElseThrow(() -> invalidResponse("SAVE_STAFF_MESSAGE action mission does not exist."));
		PatientInquiry patientInquiry = patientInquiryService.createPatientInquiry(
			mission.getMissionId(),
			payload.patientId(),
			payload.rawText(),
			payload.content(),
			toCategory(payload.category())
		);

		return AgentPlanActionExecutionResult.success(
			action.actionId(),
			action.actionType(),
			String.valueOf(patientInquiry.getPatientInquiryId()),
			"SAVE_STAFF_MESSAGE action executed."
		);
	}

	private StaffPayload validatePayload(
		AgentPlanData data,
		AgentPlanAction action,
		AgentPlanActionExecutionContext context
	) {
		if (action.payloadRef() != payloadRef() || data.payload().staffPayload() == null) {
			throw invalidResponse("SAVE_STAFF_MESSAGE action payload is invalid.");
		}
		StaffPayload payload = data.payload().staffPayload();
		validateRequired(payload.requestId(), "staffPayload.requestId");
		validateRequired(payload.sessionId(), "staffPayload.sessionId");
		validateRequired(payload.patientId(), "staffPayload.patientId");
		validateRequired(payload.taskType(), "staffPayload.taskType");
		validateRequired(payload.intent(), "staffPayload.intent");
		validateRequired(payload.category(), "staffPayload.category");
		validateRequired(payload.rawText(), "staffPayload.rawText");
		validateRequired(payload.content(), "staffPayload.content");
		validateContext(context, payload);
		return payload;
	}

	private void validateContext(AgentPlanActionExecutionContext context, StaffPayload payload) {
		if (context == null || context.request() == null) {
			throw invalidResponse("SAVE_STAFF_MESSAGE action context is missing.");
		}
		if (!payload.requestId().equals(context.request().getRequestId())
			|| !payload.sessionId().equals(context.request().getSessionId())
			|| !payload.patientId().equals(context.request().getPatientId())) {
			throw invalidResponse("SAVE_STAFF_MESSAGE action context does not match payload.");
		}
	}

	private InquiryCategory toCategory(String category) {
		try {
			return InquiryCategory.valueOf(category);
		} catch (IllegalArgumentException ex) {
			throw invalidResponse("SAVE_STAFF_MESSAGE action category is invalid.");
		}
	}

	private void validateRequired(Object value, String fieldName) {
		if (value == null || value instanceof String stringValue && stringValue.isBlank()) {
			throw invalidResponse("Agent Plan response is missing " + fieldName + ".");
		}
	}

	private AgentClientException invalidResponse(String message) {
		return new AgentClientException(AgentClientFailureType.INVALID_RESPONSE, message);
	}
}
