package com.armi.project.common.websocket.enums;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class WebSocketEventTypeTest {

	@Test
	@DisplayName("NURSE_CALL_STATUS_UPDATED 타입이 존재해야 한다")
	void nurseCallStatusUpdated_exists() {
		assertThat(WebSocketEventType.valueOf("NURSE_CALL_STATUS_UPDATED"))
			.isEqualTo(WebSocketEventType.NURSE_CALL_STATUS_UPDATED);
	}

	@Test
	@DisplayName("ROBOT_STATUS_CHANGED 타입이 존재해야 한다")
	void robotStatusChanged_exists() {
		assertThat(WebSocketEventType.valueOf("ROBOT_STATUS_CHANGED"))
			.isEqualTo(WebSocketEventType.ROBOT_STATUS_CHANGED);
	}
}
