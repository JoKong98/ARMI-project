package com.armi.project.realtime.event;

import java.time.OffsetDateTime;

public record TabletEvent(
	String eventType,
	Long missionId,
	Long requestId,
	Long sessionId,
	String tabletId,
	String missionStatus,
	String cancelReason,
	String message,
	OffsetDateTime occurredAt
) {
}
