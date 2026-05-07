package com.armi.project.common.websocket.dto.payload;

public record ConfirmationRequiredEventPayload(
	Long sessionId,
	Long requestId,
	Long chatMessageId,
	String message,
	String intent,
	boolean confirmationRequired
) {
}
