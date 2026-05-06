package com.armi.project.common.websocket.config;

import com.armi.project.common.config.CorsProperties;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@RequiredArgsConstructor
@EnableWebSocketMessageBroker
public class WebSocketConfig implements WebSocketMessageBrokerConfigurer {

	private final CorsProperties corsProperties;

	@Override
	public void registerStompEndpoints(StompEndpointRegistry registry) {
		List<String> allowedOrigins = corsProperties.allowedOrigins();
		if (allowedOrigins.isEmpty()) {
			registry.addEndpoint("/ws")
				.setAllowedOriginPatterns("*");
			return;
		}

		registry.addEndpoint("/ws")
			.setAllowedOrigins(allowedOrigins.toArray(String[]::new));
	}

	@Override
	public void configureMessageBroker(MessageBrokerRegistry registry) {
		registry.enableSimpleBroker("/topic");
		registry.setApplicationDestinationPrefixes("/app");
	}
}
