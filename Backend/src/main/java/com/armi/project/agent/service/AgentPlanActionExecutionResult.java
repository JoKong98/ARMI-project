package com.armi.project.agent.service;

import java.util.Map;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;

public record AgentPlanActionExecutionResult(
	String actionId,
	ActionType actionType,
	boolean success,
	String resultRefId,
	String message,
	String errorCode,
	Map<String, Object> metadata
) {

	public static AgentPlanActionExecutionResult success(
		String actionId,
		ActionType actionType,
		String resultRefId,
		String message
	) {
		return new AgentPlanActionExecutionResult(
			actionId,
			actionType,
			true,
			resultRefId,
			message,
			null,
			Map.of()
		);
	}

	public static AgentPlanActionExecutionResult failure(
		String actionId,
		ActionType actionType,
		String errorCode,
		String message
	) {
		return new AgentPlanActionExecutionResult(
			actionId,
			actionType,
			false,
			null,
			message,
			errorCode,
			Map.of()
		);
	}
}
