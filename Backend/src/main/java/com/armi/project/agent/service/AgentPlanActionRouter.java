package com.armi.project.agent.service;

import java.util.EnumMap;
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Component;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;

@Component
public class AgentPlanActionRouter {

	private final Map<ActionType, AgentPlanActionExecutor> executors;

	public AgentPlanActionRouter(List<AgentPlanActionExecutor> executors) {
		this.executors = mapExecutors(executors);
	}

	public AgentPlanActionExecutionResult route(
		AgentPlanData data,
		AgentPlanAction action,
		AgentPlanActionExecutionContext context
	) {
		AgentPlanActionExecutor executor = executors.get(action.actionType());
		if (executor == null) {
			throw new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"지원하지 않는 Agent ActionType입니다: " + action.actionType()
			);
		}
		return executor.execute(data, action, context);
	}

	private Map<ActionType, AgentPlanActionExecutor> mapExecutors(List<AgentPlanActionExecutor> executors) {
		Map<ActionType, AgentPlanActionExecutor> mappedExecutors = new EnumMap<>(ActionType.class);
		for (AgentPlanActionExecutor executor : executors) {
			AgentPlanActionExecutor previous = mappedExecutors.putIfAbsent(executor.actionType(), executor);
			if (previous != null) {
				throw new IllegalStateException("중복된 Agent Action Executor 매핑입니다: " + executor.actionType());
			}
		}
		return Map.copyOf(mappedExecutors);
	}
}
