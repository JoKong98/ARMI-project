package com.armi.project.controlpc.mapper;

import com.armi.project.common.websocket.enums.WebSocketEventType;

public record MappedMissionWebSocketEvent(
	WebSocketEventType eventType,
	Object payload
) {
}
