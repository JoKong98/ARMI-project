package com.armi.project.domain.mission.dto.response;

import java.time.OffsetDateTime;

public record CancelMissionResponse(
	Long missionId,
	Long requestId,
	Long sessionId,
	String tabletId,
	String previousStatus,
	String missionStatus,
	OffsetDateTime canceledAt
) {
}
