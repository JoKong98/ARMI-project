package com.armi.project.common.security.websocket;

import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import java.security.Principal;
import java.util.Set;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.ChannelInterceptor;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.stereotype.Component;

@Component
public class StaffSubscriptionChannelInterceptor implements ChannelInterceptor {

	private static final String STAFF_TOPIC_PREFIX = "/topic/staff/";
	private static final Set<String> ALLOWED_STAFF_TOPICS = Set.of(
		"/topic/staff/nurse-calls",
		"/topic/staff/inquiries",
		"/topic/staff/robots"
	);

	@Override
	public Message<?> preSend(Message<?> message, MessageChannel channel) {
		StompHeaderAccessor accessor =
			MessageHeaderAccessor.getAccessor(message, StompHeaderAccessor.class);

		if (accessor == null || !StompCommand.SUBSCRIBE.equals(accessor.getCommand())) {
			return message;
		}

		String destination = accessor.getDestination();
		if (destination == null || !destination.startsWith(STAFF_TOPIC_PREFIX)) {
			return message;
		}

		JwtAuthenticationPrincipal principal = extractPrincipal(accessor.getUser());
		if (principal == null || principal.tokenType() != TokenType.STAFF || principal.staffId() == null) {
			throw new WebSocketSubscriptionException(WebSocketErrorCode.WS_UNAUTHORIZED);
		}

		if (!ALLOWED_STAFF_TOPICS.contains(destination)) {
			throw new WebSocketSubscriptionException(WebSocketErrorCode.WS_UNAUTHORIZED);
		}

		return message;
	}

	private JwtAuthenticationPrincipal extractPrincipal(Principal user) {
		if (user instanceof UsernamePasswordAuthenticationToken authentication
			&& authentication.getPrincipal() instanceof JwtAuthenticationPrincipal principal) {
			return principal;
		}
		return null;
	}
}
