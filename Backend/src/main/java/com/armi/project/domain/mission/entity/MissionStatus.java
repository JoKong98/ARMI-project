package com.armi.project.domain.mission.entity;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

public enum MissionStatus {

	RECEIVED,
	AI_PROCESSING,
	READY,
	IN_PROGRESS,
	COMPLETED,
	FAILED,
	CANCELED,
	FALLBACK,
	POLICY_BLOCKED;

	private final Set<MissionStatus> nextStates = new HashSet<>();

	static {
		RECEIVED.nextStates.addAll(List.of(AI_PROCESSING, READY, FAILED, CANCELED, POLICY_BLOCKED, COMPLETED));
		AI_PROCESSING.nextStates.addAll(List.of(READY, FAILED, CANCELED, FALLBACK, POLICY_BLOCKED));
		READY.nextStates.addAll(List.of(IN_PROGRESS, FAILED, CANCELED, POLICY_BLOCKED, COMPLETED));
		IN_PROGRESS.nextStates.addAll(List.of(COMPLETED, FAILED, CANCELED, FALLBACK));
	}

	public boolean canTransitionTo(MissionStatus next) {
		return nextStates.contains(next);
	}

	public boolean isTerminal() {
		return nextStates.isEmpty();
	}
}
