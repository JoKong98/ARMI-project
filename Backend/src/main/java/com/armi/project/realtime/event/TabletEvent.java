package com.armi.project.realtime.event;

import java.time.OffsetDateTime;

public record TabletEvent(
	String eventType,
	Long missionId,
	Long requestId,
	Long sessionId,
	String tabletId,
	String missionStatus,
	String message,
	OffsetDateTime occurredAt
) {
}
