package com.armi.project.common.websocket.publisher;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.Map;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.common.websocket.dto.WebSocketEvent;
import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.fasterxml.jackson.databind.ObjectMapper;

class WebSocketPayloadFlattenerTest {

	private final WebSocketPayloadFlattener flattener =
		new WebSocketPayloadFlattener(new ObjectMapper().findAndRegisterModules());

	@Test
	@DisplayName("WebSocketEvent와 payload DTO를 flat payload로 변환한다")
	void flatten_flattensEnvelopePayload() {
		WebSocketEvent<MissionCanceledEventPayload> event = new WebSocketEvent<>(
			"event-1",
			WebSocketEventType.MISSION_CANCELED,
			Instant.parse("2026-05-07T00:00:00Z"),
			new MissionCanceledEventPayload(
				5001L,
				7001L,
				3001L,
				"TAB-05",
				MissionStatus.CANCELED,
				"user cancel",
				"작업이 취소되었습니다.",
				OffsetDateTime.parse("2026-05-07T09:00:00+09:00")
			)
		);

		Map<String, Object> flattened = flattener.flatten(event);

		assertThat(flattened)
			.containsEntry("type", "MISSION_CANCELED")
			.containsEntry("missionId", 5001L)
			.containsEntry("missionStatus", "CANCELED")
			.containsEntry("message", "작업이 취소되었습니다.")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt");
	}

	@Test
	@DisplayName("payload가 null이면 type만 포함한다")
	void flatten_withNullPayload_returnsTypeOnly() {
		WebSocketEvent<Object> event = new WebSocketEvent<>(
			"event-1",
			WebSocketEventType.ERROR,
			Instant.parse("2026-05-07T00:00:00Z"),
			null
		);

		assertThat(flattener.flatten(event)).containsOnly(Map.entry("type", "ERROR"));
	}
}
