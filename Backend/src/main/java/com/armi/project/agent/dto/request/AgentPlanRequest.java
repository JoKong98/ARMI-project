package com.armi.project.agent.dto.request;

import java.time.OffsetDateTime;

public record AgentPlanRequest(
	Long missionId,
	String traceId,
	String inputType,
	String text,
	String quickActionCode,
	AgentPlanContext context,
	AgentPlanMetadata metadata
) {

	public record AgentPlanContext(
		Long requestId,
		Long sessionId,
		String tabletId,
		Long patientId
	) {
	}

	public record AgentPlanMetadata(
		Long bedStationId,
		String roomCode,
		String bedNumber,
		String deviceId,
		OffsetDateTime requestedAt
	) {
	}
}
