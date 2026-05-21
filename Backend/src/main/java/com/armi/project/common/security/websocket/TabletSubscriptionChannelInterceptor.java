package com.armi.project.common.security.websocket;

import java.security.Principal;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.MessageDeliveryException;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.ChannelInterceptor;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.stereotype.Component;

import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;

@Component
public class TabletSubscriptionChannelInterceptor implements ChannelInterceptor {

	private static final Pattern TABLET_TOPIC_PATTERN = Pattern.compile("^/topic/tablets/([^/]+)(?:/(?:sessions|nurse-calls)/[^/]+)?$");

	@Override
	public Message<?> preSend(Message<?> message, MessageChannel channel) {
		StompHeaderAccessor accessor =
			MessageHeaderAccessor.getAccessor(message, StompHeaderAccessor.class);

		StompCommand command = accessor != null ? accessor.getCommand() : null;
		if (command == null || !StompCommand.SUBSCRIBE.equals(command)) {
			return message;
		}

		String destination = accessor.getDestination();
		if (destination == null) {
			return message;
		}

		Matcher matcher = TABLET_TOPIC_PATTERN.matcher(destination);
		if (!matcher.matches()) {
			return message;
		}

		JwtAuthenticationPrincipal principal = extractPrincipal(accessor.getUser());
		if (principal == null || principal.tabletId() == null) {
			throw new MessageDeliveryException("인증이 필요합니다.");
		}
		if (!principal.tabletId().equals(matcher.group(1))) {
			throw new MessageDeliveryException("TABLET_CHANNEL_FORBIDDEN");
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
