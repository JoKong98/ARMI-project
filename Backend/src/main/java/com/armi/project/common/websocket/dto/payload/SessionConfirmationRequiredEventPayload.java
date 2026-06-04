package com.armi.project.common.websocket.dto.payload;

import java.time.OffsetDateTime;

public record SessionConfirmationRequiredEventPayload(
	Long sessionId,
	Message message,
	String intent,
	String missionStatus,
	Boolean requiresConfirmation,
	OffsetDateTime createdAt
) {

	public record Message(
		String speaker,
		String text
	) {
	}
}
