package com.armi.project.agent.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.agent.dto.response.AgentPlanResponse;
import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class AgentPlanActionService {

	private final SaveRequestMissionActionExecutor saveRequestMissionActionExecutor;

	@Transactional
	public void executeSaveRequestMission(
		AgentPlanResponse.AgentPlanData data,
		AgentPlanActionExecutionContext context
	) {
		AgentPlanAction action = findSaveRequestMissionAction(data);
		if (action == null) {
			return;
		}
		saveRequestMissionActionExecutor.execute(data, action, context);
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
