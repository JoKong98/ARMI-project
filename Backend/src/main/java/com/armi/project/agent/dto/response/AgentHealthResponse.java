package com.armi.project.agent.dto.response;

import java.time.OffsetDateTime;

public record AgentHealthResponse(
	boolean success,
	AgentHealthData data,
	AgentHealthError error
) {

	public record AgentHealthData(
		String agentStatus,
		boolean ready,
		String version,
		String modelStatus,
		String toolClientStatus,
		String schemaStatus,
		OffsetDateTime checkedAt
	) {
	}

	public record AgentHealthError(
		String code,
		String message
	) {
	}
}
