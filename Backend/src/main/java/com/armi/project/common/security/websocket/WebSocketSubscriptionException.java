package com.armi.project.common.security.websocket;

import org.springframework.messaging.MessageDeliveryException;

import lombok.Getter;

@Getter
public class WebSocketSubscriptionException extends MessageDeliveryException {
	
	private final WebSocketErrorCode errorCode;
	
	public WebSocketSubscriptionException(WebSocketErrorCode errorCode) {
		super(errorCode.name());
		this.errorCode = errorCode;
	}
}
