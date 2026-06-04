package com.armi.project.common.websocket.publisher;

import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.OffsetDateTime;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.websocket.dto.payload.InquiryCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.InquiryStatusChangedEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;

@ExtendWith(MockitoExtension.class)
class StaffInquiryWebSocketPublisherTest {

	@Mock
	private WebSocketEventPublisher webSocketEventPublisher;

	@InjectMocks
	private StaffInquiryWebSocketPublisher staffInquiryWebSocketPublisher;

	@Test
	@DisplayName("의료진 문의 생성 이벤트를 의료진 채널로 발행한다")
	void inquiryCreated_sendsInquiryCreatedToStaffInquiriesTopic() {
		// given
		InquiryCreatedEventPayload payload = new InquiryCreatedEventPayload(
			1L,
			100L,
			10L,
			"R101",
			"테스트 문의 내용",
			InquiryCategory.OTHER,
			InquiryStatus.PENDING,
			OffsetDateTime.now()
		);
		when(webSocketEventPublisher.publishToStaffInquiries(eq(WebSocketEventType.INQUIRY_CREATED), eq(payload)))
			.thenReturn(true);

		// when
		boolean result = staffInquiryWebSocketPublisher.inquiryCreated(payload);

		// then
		verify(webSocketEventPublisher).publishToStaffInquiries(
			eq(WebSocketEventType.INQUIRY_CREATED),
			eq(payload)
		);
		assertTrue(result);
	}

	@Test
	@DisplayName("의료진 문의 상태 변경 이벤트를 의료진 채널로 발행한다")
	void inquiryStatusChanged_sendsInquiryStatusChangedToStaffInquiriesTopic() {
		// given
		InquiryStatusChangedEventPayload payload = new InquiryStatusChangedEventPayload(
			1L,
			100L,
			10L,
			"R101",
			"테스트 문의 내용",
			InquiryCategory.OTHER,
			InquiryStatus.RESOLVED,
			50L,
			OffsetDateTime.now(),
			OffsetDateTime.now()
		);
		when(webSocketEventPublisher.publishToStaffInquiries(eq(WebSocketEventType.INQUIRY_STATUS_CHANGED), eq(payload)))
			.thenReturn(true);

		// when
		boolean result = staffInquiryWebSocketPublisher.inquiryStatusChanged(payload);

		// then
		verify(webSocketEventPublisher).publishToStaffInquiries(
			eq(WebSocketEventType.INQUIRY_STATUS_CHANGED),
			eq(payload)
		);
		assertTrue(result);
	}
}
