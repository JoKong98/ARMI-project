package com.armi.project.common.websocket.dto.payload;

public record TabletRequestEventPayload(
	String tabletId,
	Long requestId,
	Long sessionId,
	String requestStatus
) {
}
