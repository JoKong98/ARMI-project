package com.armi.project.agent.exception;

public enum AgentClientFailureType {
	INVALID_INTERNAL_TOKEN,
	AGENT_UNAVAILABLE,
	AGENT_TIMEOUT,
	CONNECTION_FAILED,
	INVALID_RESPONSE,
	HEALTH_CHECK_FAILED
}
