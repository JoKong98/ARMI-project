package com.armi.project.common.websocket.dto.payload;

public record TabletChatMessageEventPayload(
	String tabletId,
	Long sessionId,
	Long chatMessageId,
	String senderType,
	String content
) {
}
