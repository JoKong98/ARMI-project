package com.armi.project.common.websocket.enums;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class WebSocketEventTypeTest {

	@Test
	@DisplayName("CONFIRMATION_REQUIRED event type is available")
	void confirmationRequired_isAvailable() {
		WebSocketEventType eventType = WebSocketEventType.CONFIRMATION_REQUIRED;

		assertThat(eventType.name()).isEqualTo("CONFIRMATION_REQUIRED");
	}
}
