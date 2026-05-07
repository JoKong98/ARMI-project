package com.armi.project.common.websocket.dto;

import com.armi.project.common.websocket.enums.WebSocketEventType;
import java.time.Instant;

public record WebSocketEvent<T>(
	String eventId,
	WebSocketEventType eventType,
	Instant occurredAt,
	T payload
) {
}
