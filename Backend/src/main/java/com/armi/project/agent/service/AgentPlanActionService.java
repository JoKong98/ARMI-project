package com.armi.project.agent.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.agent.dto.response.AgentPlanResponse;
import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.dto.response.AgentPlanResponse.RequestRecordPayload;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.request.service.RequestService;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class AgentPlanActionService {

	private final RequestService requestService;
	private final MissionService missionService;

	@Transactional
	public void executeSaveRequestMission(
		AgentPlanResponse.AgentPlanData data,
		AgentPlanActionExecutionContext context
	) {
		AgentPlanAction action = findSaveRequestMissionAction(data);
		if (action == null) {
			return;
		}
		if (action.payloadRef() != PayloadRef.requestRecordPayload) {
			throw invalidResponse("SAVE_REQUEST_MISSION action의 payloadRef가 올바르지 않습니다.");
		}

		RequestRecordPayload payload = data.payload().requestRecordPayload();
		validateRequestRecordPayload(payload);

		missionService.createMission(
			payload.requestId(),
			payload.sessionId(),
			payload.taskType(),
			payload.intent(),
			context.inputType()
		);
		requestService.changeStatus(context.request(), RequestStatus.PARSED);
		requestService.changeStatus(context.request(), RequestStatus.ACTION_PLANNED);
	}

	private AgentPlanAction findSaveRequestMissionAction(AgentPlanResponse.AgentPlanData data) {
		for (AgentPlanAction action : data.actionPlan()) {
			if (action.actionType() == ActionType.SAVE_REQUEST_MISSION) {
				return action;
			}
		}
		return null;
	}

	private void validateRequestRecordPayload(RequestRecordPayload payload) {
		if (payload == null) {
			throw invalidResponse("SAVE_REQUEST_MISSION action payload가 없습니다.");
		}
		validateRequired(payload.requestId(), "requestRecordPayload.requestId");
		validateRequired(payload.sessionId(), "requestRecordPayload.sessionId");
		validateRequired(payload.patientId(), "requestRecordPayload.patientId");
		validateRequired(payload.taskType(), "requestRecordPayload.taskType");
		validateRequired(payload.intent(), "requestRecordPayload.intent");
		validateRequired(payload.missionType(), "requestRecordPayload.missionType");
		validateRequired(payload.originalUtterance(), "requestRecordPayload.originalUtterance");
		validateRequired(payload.urgency(), "requestRecordPayload.urgency");
	}

	private void validateRequired(Object value, String fieldName) {
		if (value == null || value instanceof String stringValue && stringValue.isBlank()) {
			throw invalidResponse("Agent Plan 응답에 " + fieldName + "가 없습니다.");
		}
	}

	private AgentClientException invalidResponse(String message) {
		return new AgentClientException(AgentClientFailureType.INVALID_RESPONSE, message);
	}
}
