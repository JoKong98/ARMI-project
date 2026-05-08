package com.armi.project.common.websocket.dto.payload;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.OffsetDateTime;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class SessionConfirmationRequiredEventPayloadTest {

	@Test
	@DisplayName("session confirmation payload exposes question fields")
	void sessionConfirmationRequiredPayload_exposesFields() {
		OffsetDateTime createdAt = OffsetDateTime.parse("2026-05-07T09:00:00+09:00");
		SessionConfirmationRequiredEventPayload payload = new SessionConfirmationRequiredEventPayload(
			3001L,
			new SessionConfirmationRequiredEventPayload.Message("AI", "Which drink would you like?"),
			"DELIVER_OBJECT",
			"WAITING_CONFIRMATION",
			true,
			createdAt
		);

		assertThat(payload.sessionId()).isEqualTo(3001L);
		assertThat(payload.message().speaker()).isEqualTo("AI");
		assertThat(payload.message().text()).isEqualTo("Which drink would you like?");
		assertThat(payload.intent()).isEqualTo("DELIVER_OBJECT");
		assertThat(payload.missionStatus()).isEqualTo("WAITING_CONFIRMATION");
		assertThat(payload.requiresConfirmation()).isTrue();
		assertThat(payload.createdAt()).isEqualTo(createdAt);
	}

	@Test
	@DisplayName("session confirmation payload allows nullable missionStatus")
	void sessionConfirmationRequiredPayload_allowsNullableMissionStatus() {
		SessionConfirmationRequiredEventPayload payload = new SessionConfirmationRequiredEventPayload(
			3001L,
			new SessionConfirmationRequiredEventPayload.Message("AI", "Which drink would you like?"),
			"DELIVER_OBJECT",
			null,
			true,
			OffsetDateTime.parse("2026-05-07T09:00:00+09:00")
		);

		assertThat(payload.missionStatus()).isNull();
	}
}
