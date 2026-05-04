package com.armi.project.agent.service;

import org.springframework.stereotype.Component;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;

@Component
public class RobotControlActionExecutor implements AgentPlanActionExecutor {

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
		return AgentPlanActionExecutionResult.failure(
			action.actionId(),
			action.actionType(),
			"CONTROL_PC_EXECUTOR_NOT_CONNECTED",
			"Control PC 연동 Executor 연결 지점만 준비되어 있습니다."
		);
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
}
