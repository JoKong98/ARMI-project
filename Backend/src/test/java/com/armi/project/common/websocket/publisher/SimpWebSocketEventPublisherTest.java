package com.armi.project.common.websocket.publisher;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;

import java.time.Instant;
import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.messaging.MessagingException;
import org.springframework.messaging.simp.SimpMessagingTemplate;

import com.armi.project.common.websocket.dto.WebSocketEvent;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.fasterxml.jackson.databind.ObjectMapper;

@ExtendWith(MockitoExtension.class)
class SimpWebSocketEventPublisherTest {

	@Mock
	private SimpMessagingTemplate messagingTemplate;

	private SimpWebSocketEventPublisher publisher;

	@BeforeEach
	void setUp() {
		publisher = new SimpWebSocketEventPublisher(
			messagingTemplate,
			new WebSocketPayloadFlattener(new ObjectMapper().findAndRegisterModules())
		);
	}

	@Test
	@DisplayName("publish 성공 시 convertAndSend를 호출하고 true를 반환한다")
	void publish_whenSuccess_callsConvertAndSendAndReturnsTrue() {
		WebSocketEvent<String> event = createEvent(WebSocketEventType.REQUEST_RECEIVED);

		boolean result = publisher.publish("/topic/tablets/TAB-01", event);

		assertThat(result).isTrue();
		verify(messagingTemplate).convertAndSend("/topic/tablets/TAB-01", Map.of("type", "REQUEST_RECEIVED"));
	}

	@Test
	@DisplayName("publish 실패 시 예외를 전파하지 않고 false를 반환한다")
	void publish_whenMessagingFails_returnsFalseWithoutThrowing() {
		WebSocketEvent<String> event = createEvent(WebSocketEventType.REQUEST_RECEIVED);
		doThrow(new MessagingException("publish failed"))
			.when(messagingTemplate)
			.convertAndSend("/topic/tablets/TAB-01", Map.of("type", "REQUEST_RECEIVED"));

		assertThatCode(() -> {
			boolean result = publisher.publish("/topic/tablets/TAB-01", event);
			assertThat(result).isFalse();
		}).doesNotThrowAnyException();
	}

	@Test
	@DisplayName("publishToTablet은 tablet destination을 사용한다")
	void publishToTablet_usesTabletDestination() {
		WebSocketEvent<String> event = createEvent(WebSocketEventType.AI_RESPONSE);

		boolean result = publisher.publishToTablet("TAB-01", event);

		assertThat(result).isTrue();
		verify(messagingTemplate).convertAndSend("/topic/tablets/TAB-01", Map.of("type", "AI_RESPONSE"));
	}

	@Test
	@DisplayName("publishToMission은 mission destination을 사용한다")
	void publishToMission_usesMissionDestination() {
		WebSocketEvent<String> event = createEvent(WebSocketEventType.MISSION_PROGRESS);

		boolean result = publisher.publishToMission(1L, event);

		assertThat(result).isTrue();
		verify(messagingTemplate).convertAndSend("/topic/missions/1", Map.of("type", "MISSION_PROGRESS"));
	}

	@Test
	@DisplayName("publishToStaffNurseCalls는 staff nurse call destination을 사용한다")
	void publishToStaffNurseCalls_usesStaffNurseCallsDestination() {
		WebSocketEvent<String> event = createEvent(WebSocketEventType.NURSE_CALL_CREATED);

		boolean result = publisher.publishToStaffNurseCalls(event);

		assertThat(result).isTrue();
		verify(messagingTemplate).convertAndSend("/topic/staff/nurse-calls", Map.of("type", "NURSE_CALL_CREATED"));
	}

	@Test
	@DisplayName("publishToStaffInquiries는 staff inquiry destination을 사용한다")
	void publishToStaffInquiries_usesStaffInquiriesDestination() {
		WebSocketEvent<String> event = createEvent(WebSocketEventType.INQUIRY_CREATED);

		boolean result = publisher.publishToStaffInquiries(event);

		assertThat(result).isTrue();
		verify(messagingTemplate).convertAndSend("/topic/staff/inquiries", Map.of("type", "INQUIRY_CREATED"));
	}

	private WebSocketEvent<String> createEvent(WebSocketEventType eventType) {
		return new WebSocketEvent<>("event-1", eventType, Instant.parse("2026-05-06T00:00:00Z"), null);
	}
}
