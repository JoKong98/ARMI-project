package com.armi.project.agent.service;

import java.util.ArrayList;
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.agent.dto.response.AgentPlanResponse;
import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;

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
			results.add(agentPlanActionRouter.route(data, action, context));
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
		agentPlanActionRouter.route(data, action, context);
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
