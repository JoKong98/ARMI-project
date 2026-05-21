package com.armi.project.agent.service;

import org.springframework.stereotype.Component;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.dto.response.AgentPlanResponse.RequestRecordPayload;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.request.service.RequestService;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Component
@RequiredArgsConstructor
@Slf4j
public class SaveRequestMissionActionExecutor implements AgentPlanActionExecutor {

	private final RequestService requestService;
	private final MissionService missionService;

	@Override
	public ActionType actionType() {
		return ActionType.SAVE_REQUEST_MISSION;
	}

	@Override
	public PayloadRef payloadRef() {
		return PayloadRef.requestRecordPayload;
	}

	@Override
	public AgentPlanActionExecutionResult execute(
		AgentPlanData data,
		AgentPlanAction action,
		AgentPlanActionExecutionContext context
	) {
		if (action.payloadRef() != payloadRef()) {
			throw invalidResponse("SAVE_REQUEST_MISSION action의 payloadRef가 올바르지 않습니다.");
		}

		RequestRecordPayload payload = data.payload().requestRecordPayload();
		validateRequestRecordPayload(payload);
		if (isDeliveryMission(payload) && missionService.hasActiveDeliveryMission(payload.sessionId())) {
			return AgentPlanActionExecutionResult.failure(
				action.actionId(),
				action.actionType(),
				"ACTIVE_DELIVERY_MISSION_CONFLICT",
				"Active delivery mission already exists."
			);
		}

		Mission mission = missionService.createMission(
			payload.requestId(),
			payload.sessionId(),
			payload.taskType(),
			payload.intent(),
			context.inputType()
		);
		missionService.markReady(mission.getMissionId());
		log.info(
			"Agent action으로 Mission 생성 완료. requestId={}, missionId={}, taskType={}, intent={}",
			payload.requestId(),
			mission.getMissionId(),
			payload.taskType(),
			payload.intent()
		);
		requestService.changeStatus(context.request(), RequestStatus.PARSED);
		requestService.changeStatus(context.request(), RequestStatus.ACTION_PLANNED);

		return AgentPlanActionExecutionResult.success(
			action.actionId(),
			action.actionType(),
			String.valueOf(mission.getMissionId()),
			"SAVE_REQUEST_MISSION action을 실행했습니다."
		);
	}

	private boolean isDeliveryMission(RequestRecordPayload payload) {
		return payload.taskType() == TaskType.ROBOT_ACTION
			&& payload.intent() == Intent.DELIVER_OBJECT;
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
