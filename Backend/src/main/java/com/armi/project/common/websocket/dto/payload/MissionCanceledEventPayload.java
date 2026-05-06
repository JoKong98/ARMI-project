package com.armi.project.common.websocket.dto.payload;

import java.time.OffsetDateTime;

import com.armi.project.domain.mission.entity.MissionStatus;

public record MissionCanceledEventPayload(
	Long missionId,
	Long requestId,
	Long sessionId,
	String tabletId,
	MissionStatus missionStatus,
	String cancelReason,
	String message,
	OffsetDateTime occurredAt
) {
}
