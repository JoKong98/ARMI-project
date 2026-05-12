package com.armi.project.common.websocket.publisher;

import org.springframework.stereotype.Component;

import com.armi.project.common.websocket.destination.WebSocketDestinations;
import com.armi.project.common.websocket.dto.payload.NurseCallEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class NurseCallWebSocketPublisher {

	private final WebSocketEventPublisher webSocketEventPublisher;

	public boolean nurseCallStatusUpdated(String tabletId, Long nurseCallId, NurseCallEventPayload payload) {
		return webSocketEventPublisher.publishFlat(
			WebSocketDestinations.tabletNurseCall(tabletId, nurseCallId),
			WebSocketEventType.NURSE_CALL_STATUS_UPDATED,
			payload
		);
	}

	public boolean nurseCallStatusChanged(String tabletId, Long nurseCallId, NurseCallEventPayload payload) {
		return webSocketEventPublisher.publishFlat(
			WebSocketDestinations.tabletNurseCall(tabletId, nurseCallId),
			WebSocketEventType.NURSE_CALL_STATUS_CHANGED,
			payload
		);
	}
}
