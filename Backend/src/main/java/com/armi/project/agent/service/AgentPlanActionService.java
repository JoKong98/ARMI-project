package com.armi.project.agent.service;

import java.util.ArrayList;
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.agent.dto.response.AgentPlanResponse;
import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class AgentPlanActionService {

	private final AgentPlanActionRouter agentPlanActionRouter;

	@Transactional
	public List<AgentPlanActionExecutionResult> execute(
		AgentPlanResponse.AgentPlanData data,
		AgentPlanActionExecutionContext context
	) {
		List<AgentPlanActionExecutionResult> results = new ArrayList<>();
		for (AgentPlanAction action : data.actionPlan()) {
			AgentPlanActionExecutionResult result = agentPlanActionRouter.route(data, action, context);
			context.addResult(result);
			validateRequiredActionResult(action, result);
			results.add(result);
		}
		return results;
	}

	@Transactional
	public void executeSaveRequestMission(
		AgentPlanResponse.AgentPlanData data,
		AgentPlanActionExecutionContext context
	) {
		AgentPlanAction action = findSaveRequestMissionAction(data);
		if (action == null) {
			return;
		}
		AgentPlanActionExecutionResult result = agentPlanActionRouter.route(data, action, context);
		context.addResult(result);
		validateRequiredActionResult(action, result);
	}

	private void validateRequiredActionResult(AgentPlanAction action, AgentPlanActionExecutionResult result) {
		if (Boolean.TRUE.equals(action.required()) && !result.success()) {
			throw new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"Required Agent action failed. actionType=" + action.actionType()
					+ ", errorCode=" + result.errorCode()
					+ ", message=" + result.message()
			);
		}
	}

	private AgentPlanAction findSaveRequestMissionAction(AgentPlanResponse.AgentPlanData data) {
		for (AgentPlanAction action : data.actionPlan()) {
			if (action.actionType() == ActionType.SAVE_REQUEST_MISSION) {
				return action;
			}
		}
		return null;
	}
}
