package com.armi.project.agent.service;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;

public interface AgentPlanActionExecutor {

	ActionType actionType();

	PayloadRef payloadRef();

	default boolean supports(ActionType actionType) {
		return actionType() == actionType;
	}

	AgentPlanActionExecutionResult execute(
		AgentPlanData data,
		AgentPlanAction action,
		AgentPlanActionExecutionContext context
	);
}
