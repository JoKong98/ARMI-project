package com.armi.project.common.websocket.dto.payload;

import com.armi.project.domain.mission.entity.MissionStatus;

public record MissionCreatedEventPayload(
	Long missionId,
	Long requestId,
	Long sessionId,
	String tabletId,
	String intent,
	MissionStatus missionStatus,
	String message
) {
}
