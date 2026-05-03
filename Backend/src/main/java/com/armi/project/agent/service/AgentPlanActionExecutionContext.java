package com.armi.project.agent.service;

import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.request.entity.Request;

public record AgentPlanActionExecutionContext(
	Request request,
	InputType inputType
) {
}
