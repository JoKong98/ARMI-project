package com.armi.project.common.websocket.dto.payload;

import com.armi.project.domain.mission.entity.MissionStatus;

public record MissionEventPayload(
	Long missionId,
	String robotId,
	MissionStatus missionStatus,
	Integer progressRate,
	String message
) {
}
