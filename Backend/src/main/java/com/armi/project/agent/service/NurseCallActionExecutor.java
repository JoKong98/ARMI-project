package com.armi.project.agent.service;

import org.springframework.stereotype.Component;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;

@Component
public class NurseCallActionExecutor implements AgentPlanActionExecutor {

	@Override
	public ActionType actionType() {
		return ActionType.TRIGGER_NURSE_CALL;
	}

	@Override
	public PayloadRef payloadRef() {
		return PayloadRef.nurseCallPayload;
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
			"NURSE_CALL_EXECUTOR_NOT_CONNECTED",
			"간호사 호출 Executor 연결 지점만 준비되어 있습니다."
		);
	}

	private void validatePayload(AgentPlanData data, AgentPlanAction action) {
		if (action.payloadRef() != payloadRef() || data.payload().nurseCallPayload() == null) {
			throw invalidResponse("TRIGGER_NURSE_CALL action payload가 올바르지 않습니다.");
		}
	}

	private AgentClientException invalidResponse(String message) {
		return new AgentClientException(AgentClientFailureType.INVALID_RESPONSE, message);
	}
}
