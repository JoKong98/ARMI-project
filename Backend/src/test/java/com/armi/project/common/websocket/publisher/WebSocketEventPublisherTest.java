package com.armi.project.common.websocket.publisher;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

import java.time.OffsetDateTime;
import java.util.Map;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.messaging.simp.SimpMessagingTemplate;

import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.fasterxml.jackson.databind.ObjectMapper;

@ExtendWith(MockitoExtension.class)
class WebSocketEventPublisherTest {

	@Mock
	private SimpMessagingTemplate messagingTemplate;

	@Test
	@DisplayName("publish(destination, type, payload)는 FE용 flat payload를 발행한다")
	void publish_sendsFlattenedPayload() {
		WebSocketEventPublisher publisher = new WebSocketEventPublisher(
			messagingTemplate,
			new WebSocketPayloadFlattener(new ObjectMapper().findAndRegisterModules())
		);
		MissionCanceledEventPayload payload = new MissionCanceledEventPayload(
			5001L,
			7001L,
			3001L,
			"TAB-05",
			MissionStatus.CANCELED,
			"user cancel",
			"작업이 취소되었습니다.",
			OffsetDateTime.parse("2026-05-07T09:00:00+09:00")
		);

		boolean result = publisher.publish("/topic/tablets/TAB-01", WebSocketEventType.MISSION_CANCELED, payload);

		assertThat(result).isTrue();
		ArgumentCaptor<Map<String, Object>> captor = ArgumentCaptor.forClass(Map.class);
		verify(messagingTemplate).convertAndSend(eq("/topic/tablets/TAB-01"), captor.capture());
		assertThat(captor.getValue())
			.containsEntry("type", "MISSION_CANCELED")
			.containsEntry("missionId", 5001L)
			.containsEntry("missionStatus", "CANCELED")
			.containsEntry("message", "작업이 취소되었습니다.")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt");
	}
}
