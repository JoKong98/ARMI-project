package com.armi.project.common.websocket.publisher;

import org.springframework.messaging.simp.SimpMessagingTemplate;

public class SimpWebSocketEventPublisher extends WebSocketEventPublisher {

	public SimpWebSocketEventPublisher(SimpMessagingTemplate messagingTemplate) {
		super(messagingTemplate);
	}
}
