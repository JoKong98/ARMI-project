package com.armi.project.agent.service;

import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.request.entity.Request;

public record AgentPlanActionExecutionContext(
	Request request,
	InputType inputType,
	Map<ActionType, List<AgentPlanActionExecutionResult>> resultsByActionType,
	Map<String, AgentPlanActionExecutionResult> resultsByActionId
) {

	public AgentPlanActionExecutionContext(Request request, InputType inputType) {
		this(request, inputType, new EnumMap<>(ActionType.class), new HashMap<>());
	}

	public void addResult(AgentPlanActionExecutionResult result) {
		resultsByActionType.computeIfAbsent(result.actionType(), ignored -> new ArrayList<>()).add(result);
		resultsByActionId.put(result.actionId(), result);
	}

	public Optional<AgentPlanActionExecutionResult> findLatestSuccessfulResult(ActionType actionType) {
		List<AgentPlanActionExecutionResult> results = resultsByActionType.getOrDefault(actionType, List.of());
		for (int i = results.size() - 1; i >= 0; i--) {
			AgentPlanActionExecutionResult result = results.get(i);
			if (result.success()) {
				return Optional.of(result);
			}
		}
		return Optional.empty();
	}

	public Optional<AgentPlanActionExecutionResult> findResultByActionId(String actionId) {
		return Optional.ofNullable(resultsByActionId.get(actionId));
	}
}
