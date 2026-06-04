package com.armi.project.agent.service;

import org.springframework.stereotype.Component;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.dto.response.AgentPlanResponse.StaffPayload;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;
import com.armi.project.domain.patientinquiry.service.PatientInquiryService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.realtime.event.InquiryEvent;
import com.armi.project.realtime.publisher.RealtimePublisher;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class StaffMessageActionExecutor implements AgentPlanActionExecutor {

	private final PatientInquiryService patientInquiryService;
	private final MissionService missionService;
	private final SessionService sessionService;
	private final BedStationService bedStationService;
	private final RealtimePublisher realtimePublisher;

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
		Long missionId = findLinkedMissionId(context);
		PatientInquiry patientInquiry = patientInquiryService.createPatientInquiry(
			missionId,
			payload.patientId(),
			payload.rawText(),
			payload.content(),
			toCategory(payload.messageType())
		);
		Session session = sessionService.getSession(payload.sessionId());
		BedStationHomeContext bedContext = bedStationService.getHomeContextByTabletId(session.getTabletId());
		
		InquiryEvent inquiryEvent = new InquiryEvent(
			WebSocketEventType.INQUIRY_CREATED.name(),
			session.getTabletId(),
			patientInquiry.getPatientInquiryId(),
			patientInquiry.getPatientId(),
			bedContext.bedStationId(),
			bedContext.roomCode(),
			patientInquiry.getContent(),
			patientInquiry.getCategory(),
			patientInquiry.getInquiryStatus(),
			patientInquiry.getResolvedBy(),
			patientInquiry.getResolvedAt(),
			patientInquiry.getCreatedAt(),
			null, // updatedAt is not available initially or maybe same as createdAt
			"문의가 생성되었습니다."
		);
		realtimePublisher.publishInquiryEvent(inquiryEvent);

		Mission mission = missionService.getMission(missionId);
		missionService.changeStatus(mission, MissionStatus.COMPLETED);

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
		validateRequired(payload.messageType(), "staffPayload.messageType");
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

	private InquiryCategory toCategory(String messageType) {
		try {
			return InquiryCategory.valueOf(messageType);
		} catch (IllegalArgumentException ex) {
			throw invalidResponse("SAVE_STAFF_MESSAGE action messageType is invalid.");
		}
	}

	private Long findLinkedMissionId(AgentPlanActionExecutionContext context) {
		// TODO: Link dependent actions by actionId when Agent payload provides an explicit source action reference.
		String missionId = context.findLatestSuccessfulResult(ActionType.SAVE_REQUEST_MISSION)
			.map(AgentPlanActionExecutionResult::resultRefId)
			.orElseThrow(() -> invalidResponse("SAVE_STAFF_MESSAGE action mission result does not exist."));
		try {
			return Long.valueOf(missionId);
		} catch (NumberFormatException ex) {
			throw invalidResponse("SAVE_STAFF_MESSAGE action mission result is invalid.");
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
