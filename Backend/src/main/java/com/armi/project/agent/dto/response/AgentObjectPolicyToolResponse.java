package com.armi.project.agent.dto.response;

public record AgentObjectPolicyToolResponse(
	boolean success,
	AgentObjectPolicyData data,
	AgentObjectPolicyError error
) {

	public static AgentObjectPolicyToolResponse success(AgentObjectPolicyData data) {
		return new AgentObjectPolicyToolResponse(true, data, null);
	}

	public record AgentObjectPolicyData(
		Long requestId,
		String candidateObject,
		String policy,
		boolean handoverAllowed,
		Long matchedProhibitedItemId,
		String matchedItemName,
		String category,
		String blockReason
	) {
	}

	public record AgentObjectPolicyError(
		String code,
		String message
	) {
	}
}
