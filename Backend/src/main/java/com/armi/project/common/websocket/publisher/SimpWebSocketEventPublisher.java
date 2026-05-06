package com.armi.project.common.websocket.publisher;

import com.armi.project.common.websocket.destination.WebSocketDestinations;
import com.armi.project.common.websocket.dto.WebSocketEvent;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Component;

@Slf4j
@Component
@RequiredArgsConstructor
public class SimpWebSocketEventPublisher implements WebSocketEventPublisher {

	private final SimpMessagingTemplate messagingTemplate;

	@Override
	public boolean publish(String destination, WebSocketEvent<?> event) {
		try {
			messagingTemplate.convertAndSend(destination, event);
			return true;
		} catch (RuntimeException e) {
			log.warn(
				"Failed to publish WebSocket event. destination={}, eventType={}, eventId={}",
				destination,
				extractEventType(event),
				extractEventId(event),
				e
			);
			return false;
		}
	}

	@Override
	public boolean publishToTablet(String tabletId, WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.tablet(tabletId), event);
	}

	@Override
	public boolean publishToMission(Long missionId, WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.mission(missionId), event);
	}

	@Override
	public boolean publishToStaffNurseCalls(WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.staffNurseCalls(), event);
	}

	@Override
	public boolean publishToStaffInquiries(WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.staffInquiries(), event);
	}

	private WebSocketEventType extractEventType(WebSocketEvent<?> event) {
		if (event == null) {
			return null;
		}
		return event.eventType();
	}

	private String extractEventId(WebSocketEvent<?> event) {
		if (event == null) {
			return null;
		}
		return event.eventId();
	}
}
