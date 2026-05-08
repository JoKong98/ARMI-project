package com.armi.project.common.security.websocket;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.messaging.Message;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.JsonNode;

class WebSocketStompErrorHandlerTest {

	private final ObjectMapper objectMapper = new ObjectMapper();
	private final WebSocketStompErrorHandler errorHandler = new WebSocketStompErrorHandler(objectMapper);

	@Test
	@DisplayName("WebSocketSubscriptionException은 JSON 규격의 STOMP ERROR 프레임으로 변환한다")
	void handleWebSocketSubscriptionException() throws Exception {
		// given
		WebSocketSubscriptionException exception = new WebSocketSubscriptionException(WebSocketErrorCode.MISSION_CHANNEL_FORBIDDEN);

		// when
		Message<byte[]> errorMessage = errorHandler.handleClientMessageProcessingError(null, exception);

		// then
		assertThat(errorMessage).isNotNull();
		StompHeaderAccessor accessor = StompHeaderAccessor.wrap(errorMessage);
		assertThat(accessor.getMessage()).isEqualTo("MISSION_CHANNEL_FORBIDDEN");
		
		String payload = new String(errorMessage.getPayload(), StandardCharsets.UTF_8);
		JsonNode jsonNode = objectMapper.readTree(payload);
		
		assertThat(jsonNode.get("type").asText()).isEqualTo("ERROR");
		assertThat(jsonNode.get("code").asText()).isEqualTo("MISSION_CHANNEL_FORBIDDEN");
		assertThat(jsonNode.get("message").asText()).isEqualTo(WebSocketErrorCode.MISSION_CHANNEL_FORBIDDEN.getMessage());
	}

	@Test
	@DisplayName("알 수 없는 예외는 내부 메시지를 숨기고 WS_INTERNAL_ERROR JSON 응답으로 변환한다")
	void handleUnknownException() throws Exception {
		// given
		RuntimeException exception = new RuntimeException("DB Connection Timeout or Null Pointer Exception");

		// when
		Message<byte[]> errorMessage = errorHandler.handleClientMessageProcessingError(null, exception);

		// then
		assertThat(errorMessage).isNotNull();
		StompHeaderAccessor accessor = StompHeaderAccessor.wrap(errorMessage);
		assertThat(accessor.getMessage()).isEqualTo("WS_INTERNAL_ERROR");
		
		String payload = new String(errorMessage.getPayload(), StandardCharsets.UTF_8);
		JsonNode jsonNode = objectMapper.readTree(payload);
		
		assertThat(jsonNode.get("type").asText()).isEqualTo("ERROR");
		assertThat(jsonNode.get("code").asText()).isEqualTo("WS_INTERNAL_ERROR");
		assertThat(jsonNode.get("message").asText()).isEqualTo(WebSocketErrorCode.WS_INTERNAL_ERROR.getMessage());
	}
}
