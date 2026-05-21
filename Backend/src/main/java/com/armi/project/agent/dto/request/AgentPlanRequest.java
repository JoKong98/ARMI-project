package com.armi.project.agent.dto.request;

import java.time.OffsetDateTime;

import com.fasterxml.jackson.annotation.JsonFormat;

public record AgentPlanRequest(
	Long requestId,
	String traceId,
	Long sessionId,
	String tabletId,
	Long patientId,
	String inputType,
	String utterance,
	String quickActionCode,
	AgentPlanMetadata metadata
) {

	public record AgentPlanMetadata(
		Long bedStationId,
		String roomCode,
		String bedNumber,
		String deviceId,
		@JsonFormat(shape = JsonFormat.Shape.STRING)
		OffsetDateTime requestedAt
	) {
	}
}
