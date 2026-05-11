package com.armi.project.agent.service;

import java.util.Map;

import org.springframework.stereotype.Component;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.dto.response.AgentPlanResponse.RobotTaskPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.SystemControlPayload;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.controlpc.dto.EmergencyStopDispatchCommand;
import com.armi.project.controlpc.dto.RobotControlDispatchResult;
import com.armi.project.controlpc.dto.RobotTaskDispatchCommand;
import com.armi.project.controlpc.service.RobotControlDispatchService;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.TaskType;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class RobotControlActionExecutor implements AgentPlanActionExecutor {

	private final RobotControlDispatchService robotControlDispatchService;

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
		validatePayload(data, action);
		if (action.payloadRef() == PayloadRef.robotTaskPayload) {
			return executeRobotTask(data.payload().robotTaskPayload(), action, context);
		}
		if (action.payloadRef() == PayloadRef.systemControlPayload) {
			return executeEmergencyStop(data.payload().systemControlPayload(), action);
		}
		throw invalidResponse("INVOKE_CONTROL_PC action payloadRef가 올바르지 않습니다.");
	}

	private void validatePayload(AgentPlanData data, AgentPlanAction action) {
		if (action.payloadRef() == PayloadRef.robotTaskPayload && data.payload().robotTaskPayload() != null) {
			return;
		}
		if (action.payloadRef() == PayloadRef.systemControlPayload && data.payload().systemControlPayload() != null) {
			return;
		}
		throw invalidResponse("INVOKE_CONTROL_PC action payload가 올바르지 않습니다.");
	}

	private AgentClientException invalidResponse(String message) {
		return new AgentClientException(AgentClientFailureType.INVALID_RESPONSE, message);
	}

	private AgentPlanActionExecutionResult executeRobotTask(
		RobotTaskPayload payload,
		AgentPlanAction action,
		AgentPlanActionExecutionContext context
	) {
		validateRobotTaskPayload(payload);
		Long missionId = findMissionId(context, action);
		RobotControlDispatchResult result = robotControlDispatchService.dispatchRobotTask(new RobotTaskDispatchCommand(
			missionId,
			metadataString(payload.metadata(), "robotId", "deviceId"),
			payload.requestId(),
			payload.sessionId(),
			payload.patientId(),
			metadataString(payload.metadata(), "tabletId"),
			metadataLong(payload.metadata(), "bedStationId"),
			payload.intent(),
			payload.targetObject(),
			payload.handoverTargetLocation(),
			action.timeoutMs(),
			maxRetry(action)
		));
		return toExecutionResult(action, result);
	}

	private AgentPlanActionExecutionResult executeEmergencyStop(
		SystemControlPayload payload,
		AgentPlanAction action
	) {
		validateSystemControlPayload(payload);
		RobotControlDispatchResult result = robotControlDispatchService.emergencyStop(new EmergencyStopDispatchCommand(
			metadataString(payload.metadata(), "tabletId"),
			metadataString(payload.metadata(), "robotId", "deviceId"),
			payload.requestId(),
			payload.sessionId(),
			payload.patientId(),
			metadataLong(payload.metadata(), "bedStationId"),
			payload.reason(),
			action.timeoutMs(),
			maxRetry(action)
		));
		return toExecutionResult(action, result);
	}

	private Long findMissionId(AgentPlanActionExecutionContext context, AgentPlanAction action) {
		if (context == null) {
			throw invalidResponse("INVOKE_CONTROL_PC action 실행 컨텍스트가 없습니다.");
		}
		return context.findLatestSuccessfulResult(ActionType.SAVE_REQUEST_MISSION)
			.map(AgentPlanActionExecutionResult::resultRefId)
			.map(this::parseMissionId)
			.orElseThrow(() -> invalidResponse(
				"INVOKE_CONTROL_PC action 전에 성공한 SAVE_REQUEST_MISSION 결과가 없습니다. actionId="
					+ action.actionId()
			));
	}

	private Long parseMissionId(String missionId) {
		try {
			return Long.valueOf(missionId);
		} catch (NumberFormatException e) {
			throw invalidResponse("SAVE_REQUEST_MISSION resultRefId가 missionId 형식이 아닙니다.");
		}
	}

	private void validateRobotTaskPayload(RobotTaskPayload payload) {
		validateRequired(payload.taskType(), "robotTaskPayload.taskType");
		validateRequired(payload.intent(), "robotTaskPayload.intent");
		validateRequired(payload.requestId(), "robotTaskPayload.requestId");
		validateRequired(payload.sessionId(), "robotTaskPayload.sessionId");
		validateRequired(payload.patientId(), "robotTaskPayload.patientId");
		if (payload.taskType() != TaskType.ROBOT_ACTION) {
			throw invalidResponse("robotTaskPayload.taskType은 ROBOT_ACTION이어야 합니다.");
		}
		if (payload.intent() == Intent.DELIVER_OBJECT) {
			validateRequired(payload.targetObject(), "robotTaskPayload.targetObject");
			validateRequired(payload.handoverTargetLocation(), "robotTaskPayload.handoverTargetLocation");
			return;
		}
		if (payload.intent() == Intent.RETURN_HOME) {
			return;
		}
		throw invalidResponse("지원하지 않는 robotTaskPayload.intent입니다: " + payload.intent());
	}

	private void validateSystemControlPayload(SystemControlPayload payload) {
		validateRequired(payload.taskType(), "systemControlPayload.taskType");
		validateRequired(payload.intent(), "systemControlPayload.intent");
		validateRequired(payload.controlType(), "systemControlPayload.controlType");
		validateRequired(payload.requestId(), "systemControlPayload.requestId");
		validateRequired(payload.sessionId(), "systemControlPayload.sessionId");
		validateRequired(payload.patientId(), "systemControlPayload.patientId");
		if (payload.taskType() != TaskType.SYSTEM_CONTROL) {
			throw invalidResponse("systemControlPayload.taskType은 SYSTEM_CONTROL이어야 합니다.");
		}
		if (payload.intent() != Intent.EMERGENCY_STOP || !"EMERGENCY_STOP".equals(payload.controlType())) {
			throw invalidResponse("systemControlPayload는 EMERGENCY_STOP 제어 요청이어야 합니다.");
		}
	}

	private void validateRequired(Object value, String fieldName) {
		if (value == null || value instanceof String stringValue && stringValue.isBlank()) {
			throw invalidResponse("Agent Plan 응답에 " + fieldName + "가 없습니다.");
		}
	}

	private AgentPlanActionExecutionResult toExecutionResult(
		AgentPlanAction action,
		RobotControlDispatchResult result
	) {
		if (result.success()) {
			return AgentPlanActionExecutionResult.success(
				action.actionId(),
				action.actionType(),
				String.valueOf(result.missionId()),
				result.message()
			);
		}
		return AgentPlanActionExecutionResult.failure(
			action.actionId(),
			action.actionType(),
			result.errorCode(),
			result.message()
		);
	}

	private String metadataString(Map<String, Object> metadata, String... keys) {
		if (metadata == null) {
			return null;
		}
		for (String key : keys) {
			Object value = metadata.get(key);
			if (value != null && !value.toString().isBlank()) {
				return value.toString();
			}
		}
		return null;
	}

	private Long metadataLong(Map<String, Object> metadata, String key) {
		String value = metadataString(metadata, key);
		if (value == null) {
			return null;
		}
		try {
			return Long.valueOf(value);
		} catch (NumberFormatException e) {
			throw invalidResponse("metadata." + key + "가 Long 형식이 아닙니다.");
		}
	}

	private Integer maxRetry(AgentPlanAction action) {
		return action.retryPolicy() == null ? null : action.retryPolicy().maxRetry();
	}
}
