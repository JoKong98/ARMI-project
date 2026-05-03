package com.armi.project.agent.dto.request;

public record AgentObjectPolicyToolRequest(
	Long requestId,
	Long sessionId,
	String tabletId,
	Long patientId,
	String candidateObject,
	AgentObjectPolicyMetadata metadata
) {

	public record AgentObjectPolicyMetadata(
		Long bedStationId,
		String roomCode,
		String bedNumber
	) {
	}
}
