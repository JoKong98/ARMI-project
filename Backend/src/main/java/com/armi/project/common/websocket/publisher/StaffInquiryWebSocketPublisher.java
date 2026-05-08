package com.armi.project.common.websocket.publisher;

import org.springframework.stereotype.Component;

import com.armi.project.common.websocket.dto.payload.InquiryCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.InquiryStatusChangedEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class StaffInquiryWebSocketPublisher {

	private final WebSocketEventPublisher webSocketEventPublisher;

	public boolean inquiryCreated(InquiryCreatedEventPayload payload) {
		return webSocketEventPublisher.publishToStaffInquiries(
			WebSocketEventType.INQUIRY_CREATED,
			payload
		);
	}

	public boolean inquiryStatusChanged(InquiryStatusChangedEventPayload payload) {
		return webSocketEventPublisher.publishToStaffInquiries(
			WebSocketEventType.INQUIRY_STATUS_CHANGED,
			payload
		);
	}
}
