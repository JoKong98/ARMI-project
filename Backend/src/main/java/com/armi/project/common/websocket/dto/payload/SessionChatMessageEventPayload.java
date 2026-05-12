package com.armi.project.common.websocket.dto.payload;

import java.time.OffsetDateTime;

public record SessionChatMessageEventPayload(
	Long sessionId,
	Long chatMessageId,
	String speaker,
	String text,
	String intent,
	Long missionId,
	OffsetDateTime createdAt
) {
}
