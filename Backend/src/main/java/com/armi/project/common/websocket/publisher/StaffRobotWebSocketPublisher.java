package com.armi.project.common.websocket.publisher;

import org.springframework.stereotype.Component;

import com.armi.project.common.websocket.dto.payload.StaffRobotStatusEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class StaffRobotWebSocketPublisher {

	private final WebSocketEventPublisher webSocketEventPublisher;

	public boolean publishStatusChanged(StaffRobotStatusEventPayload payload) {
		return webSocketEventPublisher.publishToStaffRobots(WebSocketEventType.ROBOT_STATUS_CHANGED, payload);
	}
}
