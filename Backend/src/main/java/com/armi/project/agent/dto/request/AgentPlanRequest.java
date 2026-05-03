package com.armi.project.agent.dto.request;

import java.time.OffsetDateTime;
import java.util.List;

public record AgentPlanRequest(
	Long requestId,
	String traceId,
	Long sessionId,
	String tabletId,
	Long patientId,
	String inputType,
	String utterance,
	String quickButtonCode,
	Boolean hasActiveMission,
	Boolean hasActiveNurseCall,
	AgentPlanActiveMissionSummary activeMissionSummary,
	List<AgentPlanConversationMessage> conversationHistory,
	AgentPlanMetadata metadata
) {

	public record AgentPlanActiveMissionSummary(
		Long missionId,
		String taskType,
		String intent,
		String missionStatus,
		String requestedTarget
	) {
	}

	public record AgentPlanConversationMessage(
		String speaker,
		String text,
		OffsetDateTime createdAt
	) {
	}

	public record AgentPlanMetadata(
		String roomId,
		String bedId,
		String deviceId
	) {
	}
}
