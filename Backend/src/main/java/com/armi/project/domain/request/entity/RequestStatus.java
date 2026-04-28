package com.armi.project.domain.request.entity;

public enum RequestStatus {
	RECEIVED,
	AI_PROCESSING,
	PARSED,
	ACTION_PLANNED,
	COMPLETED,
	FAILED,
	FALLBACK,
	POLICY_BLOCKED
}
