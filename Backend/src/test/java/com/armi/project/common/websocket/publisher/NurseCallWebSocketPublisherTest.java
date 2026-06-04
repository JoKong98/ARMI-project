package com.armi.project.common.websocket.publisher;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

import java.time.OffsetDateTime;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.websocket.destination.WebSocketDestinations;
import com.armi.project.common.websocket.dto.payload.NurseCallEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;

@ExtendWith(MockitoExtension.class)
class NurseCallWebSocketPublisherTest {

	@Mock
	private WebSocketEventPublisher webSocketEventPublisher;

	@InjectMocks
	private NurseCallWebSocketPublisher nurseCallWebSocketPublisher;

	@Test
	@DisplayName("간호사 호출 상태 변경 이벤트를 상세 채널로 발행한다 (UPDATED)")
	void nurseCallStatusUpdated_publishesEvent() {
		// given
		String tabletId = "TAB-001";
		Long nurseCallId = 5001L;
		NurseCallEventPayload payload = createPayload(nurseCallId);

		// when
		nurseCallWebSocketPublisher.nurseCallStatusUpdated(tabletId, nurseCallId, payload);

		// then
		verify(webSocketEventPublisher).publishFlat(
			eq(WebSocketDestinations.tabletNurseCall(tabletId, nurseCallId)),
			eq(WebSocketEventType.NURSE_CALL_STATUS_UPDATED),
			eq(payload)
		);
	}

	@Test
	@DisplayName("간호사 호출 상태 변경 이벤트를 상세 채널로 발행한다 (CHANGED)")
	void nurseCallStatusChanged_publishesEvent() {
		// given
		String tabletId = "TAB-001";
		Long nurseCallId = 5001L;
		NurseCallEventPayload payload = createPayload(nurseCallId);

		// when
		nurseCallWebSocketPublisher.nurseCallStatusChanged(tabletId, nurseCallId, payload);

		// then
		verify(webSocketEventPublisher).publishFlat(
			eq(WebSocketDestinations.tabletNurseCall(tabletId, nurseCallId)),
			eq(WebSocketEventType.NURSE_CALL_STATUS_CHANGED),
			eq(payload)
		);
	}

	private NurseCallEventPayload createPayload(Long nurseCallId) {
		return new NurseCallEventPayload(
			nurseCallId,
			101L,
			201L,
			301L,
			401L,
			NurseCallStatus.IN_PROGRESS,
			NurseCallPriority.NORMAL,
			OffsetDateTime.now(),
			null,
			true,
			"간호사 호출 상태가 변경되었습니다."
		);
	}
}
