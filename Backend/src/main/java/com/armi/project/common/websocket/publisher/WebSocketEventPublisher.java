package com.armi.project.common.websocket.publisher;

import com.armi.project.common.websocket.destination.WebSocketDestinations;
import com.armi.project.common.websocket.dto.WebSocketEvent;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Component;

@Slf4j
@Component
@RequiredArgsConstructor
public class WebSocketEventPublisher {

	private final SimpMessagingTemplate messagingTemplate;
	private final WebSocketPayloadFlattener webSocketPayloadFlattener;

	public boolean publish(String destination, WebSocketEventType type, Object payload) {
		WebSocketEvent<Object> event = new WebSocketEvent<>(
			UUID.randomUUID().toString(),
			type,
			Instant.now(),
			payload
		);
		return publish(destination, event);
	}

	public boolean publish(String destination, WebSocketEvent<?> event) {
		try {
			Map<String, Object> flatPayload = webSocketPayloadFlattener.flatten(event);
			messagingTemplate.convertAndSend(destination, flatPayload);
			log.debug(
				"WebSocket 이벤트 발행 완료. destination={}, eventType={}, eventId={}",
				destination,
				extractEventType(event),
				extractEventId(event)
			);
			return true;
		} catch (RuntimeException e) {
			log.warn(
				"WebSocket 이벤트 발행 실패. destination={}, eventType={}, eventId={}",
				destination,
				extractEventType(event),
				extractEventId(event),
				e
			);
			return false;
		}
	}

	public boolean publishFlat(String destination, WebSocketEventType type, Object payload) {
		WebSocketEvent<Object> event = new WebSocketEvent<>(
			UUID.randomUUID().toString(),
			type,
			Instant.now(),
			payload
		);
		try {
			Map<String, Object> flatPayload = webSocketPayloadFlattener.flatten(event);
			messagingTemplate.convertAndSend(destination, flatPayload);
			log.debug(
				"WebSocket 이벤트 발행 완료. destination={}, eventType={}, eventId={}",
				destination,
				type,
				event.eventId()
			);
			return true;
		} catch (RuntimeException e) {
			log.warn(
				"WebSocket flat 이벤트 발행 실패. destination={}, eventType={}, eventId={}",
				destination,
				type,
				event.eventId(),
				e
			);
			return false;
		}
	}

	public boolean publishToTablet(String tabletId, WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.tablet(tabletId), event);
	}

	public boolean publishToMission(Long missionId, WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.mission(missionId), event);
	}

	public boolean publishToStaffNurseCalls(WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.staffNurseCalls(), event);
	}

	public boolean publishToStaffNurseCalls(WebSocketEventType type, Object payload) {
		return publishFlat(WebSocketDestinations.staffNurseCalls(), type, payload);
	}

	public boolean publishToStaffInquiries(WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.staffInquiries(), event);
	}

	public boolean publishToStaffInquiries(WebSocketEventType type, Object payload) {
		return publishFlat(WebSocketDestinations.staffInquiries(), type, payload);
	}

	public boolean publishToStaffRobots(WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.staffRobots(), event);
	}

	public boolean publishToStaffRobots(WebSocketEventType type, Object payload) {
		return publishFlat(WebSocketDestinations.staffRobots(), type, payload);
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
