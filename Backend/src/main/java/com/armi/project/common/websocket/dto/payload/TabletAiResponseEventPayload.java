package com.armi.project.common.websocket.dto.payload;

public record TabletAiResponseEventPayload(
	String tabletId,
	Long requestId,
	Long sessionId,
	String responseText
) {
}
