package com.armi.project.common.security.websocket;

public record WebSocketErrorResponse(
	String type,
	String code,
	String message
) {
	public static WebSocketErrorResponse from(WebSocketErrorCode errorCode) {
		return new WebSocketErrorResponse("ERROR", errorCode.name(), errorCode.getMessage());
	}
}
