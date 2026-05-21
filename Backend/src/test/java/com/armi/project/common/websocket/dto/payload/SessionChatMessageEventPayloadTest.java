package com.armi.project.common.websocket.dto.payload;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.OffsetDateTime;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class SessionChatMessageEventPayloadTest {

	@Test
	@DisplayName("session chat message payload exposes conversation message fields")
	void sessionChatMessagePayload_exposesFields() {
		OffsetDateTime createdAt = OffsetDateTime.parse("2026-05-07T09:00:00+09:00");
		SessionChatMessageEventPayload payload = new SessionChatMessageEventPayload(
			3001L,
			11001L,
			"AI",
			"I will bring water.",
			"DELIVER_OBJECT",
			5001L,
			createdAt
		);

		assertThat(payload.sessionId()).isEqualTo(3001L);
		assertThat(payload.chatMessageId()).isEqualTo(11001L);
		assertThat(payload.speaker()).isEqualTo("AI");
		assertThat(payload.text()).isEqualTo("I will bring water.");
		assertThat(payload.intent()).isEqualTo("DELIVER_OBJECT");
		assertThat(payload.missionId()).isEqualTo(5001L);
		assertThat(payload.createdAt()).isEqualTo(createdAt);
	}

	@Test
	@DisplayName("session chat message payload allows nullable missionId")
	void sessionChatMessagePayload_allowsNullableMissionId() {
		SessionChatMessageEventPayload payload = new SessionChatMessageEventPayload(
			3001L,
			11001L,
			"AI",
			"Here is the answer.",
			"INFO_REQUEST",
			null,
			OffsetDateTime.parse("2026-05-07T09:00:00+09:00")
		);

		assertThat(payload.missionId()).isNull();
	}
}
