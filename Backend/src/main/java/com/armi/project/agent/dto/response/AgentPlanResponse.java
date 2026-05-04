package com.armi.project.agent.dto.response;

import java.util.List;
import java.util.Map;

public record AgentPlanResponse(
	boolean success,
	AgentPlanData data,
	AgentPlanError error
) {

	public record AgentPlanData(
		Long requestId,
		Long sessionId,
		Long patientId,
		String agentState,
		String taskType,
		String intent,
		Double intentConfidence,
		String urgency,
		String responseText,
		List<Map<String, Object>> actionPlan,
		Map<String, Object> payload,
		Map<String, Object> loopMeta
	) {
	}

	public record AgentPlanError(
		String code,
		String message
	) {
	}
}
