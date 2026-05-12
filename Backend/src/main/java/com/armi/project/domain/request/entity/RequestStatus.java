package com.armi.project.domain.request.entity;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

public enum RequestStatus {

	RECEIVED,
	AI_PROCESSING,
	PARSED,
	ACTION_PLANNED,
	COMPLETED,
	FAILED,
	FALLBACK,
	POLICY_BLOCKED;

	private final Set<RequestStatus> nextStates = new HashSet<>();

	static {
		RECEIVED.nextStates.addAll(List.of(AI_PROCESSING, FAILED, POLICY_BLOCKED, COMPLETED));
		AI_PROCESSING.nextStates.addAll(List.of(PARSED, COMPLETED, FAILED, FALLBACK, POLICY_BLOCKED));
		PARSED.nextStates.addAll(List.of(ACTION_PLANNED, FAILED, FALLBACK, POLICY_BLOCKED));
		ACTION_PLANNED.nextStates.addAll(List.of(COMPLETED, FAILED, POLICY_BLOCKED));
	}

	public boolean canTransitionTo(RequestStatus next) {
		return nextStates.contains(next);
	}

	public boolean isTerminal() {
		return nextStates.isEmpty();
	}
}
