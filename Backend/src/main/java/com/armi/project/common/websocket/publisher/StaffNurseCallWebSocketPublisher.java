package com.armi.project.common.websocket.publisher;

import org.springframework.stereotype.Component;

import com.armi.project.common.websocket.dto.payload.NurseCallCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.NurseCallStatusChangedEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class StaffNurseCallWebSocketPublisher {

	private final WebSocketEventPublisher webSocketEventPublisher;

	public boolean publishCreated(NurseCallCreatedEventPayload payload) {
		return webSocketEventPublisher.publishToStaffNurseCalls(
			WebSocketEventType.NURSE_CALL_CREATED,
			payload
		);
	}

	public boolean publishStatusChanged(NurseCallStatusChangedEventPayload payload) {
		return webSocketEventPublisher.publishToStaffNurseCalls(
			WebSocketEventType.NURSE_CALL_STATUS_CHANGED,
			payload
		);
	}
}
