package com.armi.project.domain.mission.service;

import java.util.Set;

import com.armi.project.domain.mission.entity.MissionStatus;

final class MissionActivePolicy {

	private static final Set<MissionStatus> ACTIVE_MISSION_STATUSES = Set.of(
		MissionStatus.RECEIVED,
		MissionStatus.AI_PROCESSING,
		MissionStatus.READY,
		MissionStatus.IN_PROGRESS
	);

	private MissionActivePolicy() {
	}

	static Set<MissionStatus> activeMissionStatuses() {
		return ACTIVE_MISSION_STATUSES;
	}
}
