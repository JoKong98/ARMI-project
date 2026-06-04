package com.armi.project.common.websocket.config;

import com.armi.project.common.config.CorsProperties;
import com.armi.project.common.security.websocket.JwtChannelInterceptor;
import com.armi.project.common.security.websocket.StaffSubscriptionChannelInterceptor;
import com.armi.project.common.security.websocket.TabletSubscriptionChannelInterceptor;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.messaging.simp.config.ChannelRegistration;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@RequiredArgsConstructor
@EnableWebSocketMessageBroker
public class WebSocketConfig implements WebSocketMessageBrokerConfigurer {

	private final CorsProperties corsProperties;
	private final JwtChannelInterceptor jwtChannelInterceptor;
	private final StaffSubscriptionChannelInterceptor staffSubscriptionChannelInterceptor;
	private final TabletSubscriptionChannelInterceptor tabletSubscriptionChannelInterceptor;
	private final com.armi.project.common.security.websocket.MissionSubscriptionChannelInterceptor missionSubscriptionChannelInterceptor;
	private final com.armi.project.common.security.websocket.WebSocketStompErrorHandler webSocketStompErrorHandler;
	@Qualifier("webSocketHeartbeatScheduler")
	private final TaskScheduler webSocketHeartbeatScheduler;

	@Override
	public void registerStompEndpoints(StompEndpointRegistry registry) {
		registry.setErrorHandler(webSocketStompErrorHandler);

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
		registry.enableSimpleBroker("/topic")
			.setTaskScheduler(webSocketHeartbeatScheduler)
			.setHeartbeatValue(new long[] {10000, 10000});
		registry.setApplicationDestinationPrefixes("/app");
	}

	@Override
	public void configureClientInboundChannel(ChannelRegistration registration) {
		registration.interceptors(jwtChannelInterceptor, staffSubscriptionChannelInterceptor, tabletSubscriptionChannelInterceptor, missionSubscriptionChannelInterceptor);
	}
}
