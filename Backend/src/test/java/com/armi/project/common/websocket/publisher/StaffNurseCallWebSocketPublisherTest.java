package com.armi.project.common.websocket.publisher;

import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.OffsetDateTime;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.websocket.dto.payload.NurseCallCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.NurseCallStatusChangedEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;

@ExtendWith(MockitoExtension.class)
class StaffNurseCallWebSocketPublisherTest {

	@Mock
	private WebSocketEventPublisher webSocketEventPublisher;

	@InjectMocks
	private StaffNurseCallWebSocketPublisher staffNurseCallWebSocketPublisher;

	@Test
	@DisplayName("간호사 호출 생성 이벤트를 의료진 채널로 발행한다")
	void publishCreated_sendsNurseCallCreatedToStaffNurseCallsTopic() {
		// given
		NurseCallCreatedEventPayload payload = new NurseCallCreatedEventPayload(
			1L,
			100L,
			10L,
			"R101",
			NurseCallPriority.EMERGENCY
		);
		when(webSocketEventPublisher.publishToStaffNurseCalls(eq(WebSocketEventType.NURSE_CALL_CREATED), eq(payload)))
			.thenReturn(true);

		// when
		staffNurseCallWebSocketPublisher.publishCreated(payload);

		// then
		verify(webSocketEventPublisher).publishToStaffNurseCalls(
			eq(WebSocketEventType.NURSE_CALL_CREATED),
			eq(payload)
		);
	}

	@Test
	@DisplayName("간호사 호출 상태 변경 이벤트를 의료진 채널로 발행한다")
	void publishStatusChanged_sendsNurseCallStatusChangedToStaffNurseCallsTopic() {
		// given
		NurseCallStatusChangedEventPayload payload = new NurseCallStatusChangedEventPayload(
			1L,
			NurseCallStatus.IN_PROGRESS,
			null,
			null
		);
		when(webSocketEventPublisher.publishToStaffNurseCalls(eq(WebSocketEventType.NURSE_CALL_STATUS_CHANGED), eq(payload)))
			.thenReturn(true);

		// when
		staffNurseCallWebSocketPublisher.publishStatusChanged(payload);

		// then
		verify(webSocketEventPublisher).publishToStaffNurseCalls(
			eq(WebSocketEventType.NURSE_CALL_STATUS_CHANGED),
			eq(payload)
		);
	}

	@Test
	@DisplayName("위임 발행 실패 시 false를 반환한다 (생성)")
	void publishCreated_returnsFalse_whenDelegatePublishFails() {
		// given
		NurseCallCreatedEventPayload payload = new NurseCallCreatedEventPayload(
			1L, 100L, 10L, "R101", NurseCallPriority.EMERGENCY
		);
		when(webSocketEventPublisher.publishToStaffNurseCalls(eq(WebSocketEventType.NURSE_CALL_CREATED), eq(payload)))
			.thenReturn(false);

		// when
		boolean result = staffNurseCallWebSocketPublisher.publishCreated(payload);

		// then
		assert !result;
	}

	@Test
	@DisplayName("위임 발행 실패 시 false를 반환한다 (상태 변경)")
	void publishStatusChanged_returnsFalse_whenDelegatePublishFails() {
		// given
		NurseCallStatusChangedEventPayload payload = new NurseCallStatusChangedEventPayload(
			1L, NurseCallStatus.RESOLVED, 50L, OffsetDateTime.now()
		);
		when(webSocketEventPublisher.publishToStaffNurseCalls(eq(WebSocketEventType.NURSE_CALL_STATUS_CHANGED), eq(payload)))
			.thenReturn(false);

		// when
		boolean result = staffNurseCallWebSocketPublisher.publishStatusChanged(payload);

		// then
		assert !result;
	}
}
