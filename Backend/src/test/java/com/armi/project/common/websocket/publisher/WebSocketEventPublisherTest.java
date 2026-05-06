package com.armi.project.common.websocket.publisher;

import com.armi.project.common.websocket.dto.WebSocketEvent;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.messaging.simp.SimpMessagingTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class WebSocketEventPublisherTest {

	@InjectMocks
	private WebSocketEventPublisher publisher;

	@Mock
	private SimpMessagingTemplate messagingTemplate;

	@Test
	@DisplayName("event type과 payload를 WebSocketEvent envelope에 담아 발행한다")
	void publish_wrapsPayloadWithWebSocketEvent() {
		String payload = "payload";

		boolean result = publisher.publish("/topic/tablets/TAB-01", WebSocketEventType.REQUEST_RECEIVED, payload);

		assertThat(result).isTrue();
		ArgumentCaptor<WebSocketEvent<?>> captor = ArgumentCaptor.forClass(WebSocketEvent.class);
		verify(messagingTemplate).convertAndSend(eq("/topic/tablets/TAB-01"), captor.capture());

		WebSocketEvent<?> event = captor.getValue();
		assertThat(event.eventId()).isNotBlank();
		assertThat(event.eventType()).isEqualTo(WebSocketEventType.REQUEST_RECEIVED);
		assertThat(event.occurredAt()).isNotNull();
		assertThat(event.payload()).isSameAs(payload);
	}
}
