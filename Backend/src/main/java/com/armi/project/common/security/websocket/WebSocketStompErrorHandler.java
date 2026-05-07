package com.armi.project.common.security.websocket;

import java.nio.charset.StandardCharsets;

import org.springframework.messaging.Message;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.stereotype.Component;
import org.springframework.web.socket.messaging.StompSubProtocolErrorHandler;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class WebSocketStompErrorHandler extends StompSubProtocolErrorHandler {

	private final ObjectMapper objectMapper;

	@Override
	public Message<byte[]> handleClientMessageProcessingError(Message<byte[]> clientMessage, Throwable ex) {
		Throwable cause = ex.getCause() != null ? ex.getCause() : ex;
		
		WebSocketErrorCode errorCode;
		if (cause instanceof WebSocketSubscriptionException wsEx) {
			errorCode = wsEx.getErrorCode();
		} else if (ex instanceof WebSocketSubscriptionException wsEx) {
			errorCode = wsEx.getErrorCode();
		} else {
			errorCode = WebSocketErrorCode.WS_INTERNAL_ERROR;
		}
		
		WebSocketErrorResponse errorResponse = WebSocketErrorResponse.from(errorCode);
		byte[] payload;
		try {
			payload = objectMapper.writeValueAsBytes(errorResponse);
		} catch (JsonProcessingException e) {
			payload = ("{\"type\":\"ERROR\",\"code\":\"" + errorCode.name() + "\",\"message\":\"" + errorCode.getMessage() + "\"}").getBytes(StandardCharsets.UTF_8);
		}
		
		StompHeaderAccessor accessor = StompHeaderAccessor.create(StompCommand.ERROR);
		accessor.setMessage(errorCode.name());
		accessor.setLeaveMutable(true);
		
		return MessageBuilder.createMessage(payload, accessor.getMessageHeaders());
	}
}
