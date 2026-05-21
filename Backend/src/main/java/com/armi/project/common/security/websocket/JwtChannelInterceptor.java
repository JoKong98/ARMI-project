package com.armi.project.common.security.websocket;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.JwtClaims;
import com.armi.project.common.security.jwt.JwtConstants;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.common.security.jwt.TokenType;
import lombok.RequiredArgsConstructor;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.MessageDeliveryException;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.ChannelInterceptor;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.stereotype.Component;

import java.util.List;

@Component
@RequiredArgsConstructor
public class JwtChannelInterceptor implements ChannelInterceptor {

	private final JwtProvider jwtProvider;

	@Override
	public Message<?> preSend(Message<?> message, MessageChannel channel) {
		StompHeaderAccessor accessor =
			MessageHeaderAccessor.getAccessor(message, StompHeaderAccessor.class);

		StompCommand command = accessor != null ? accessor.getCommand() : null;
		if (command == null || !StompCommand.CONNECT.equals(command)) {
			return message;
		}

		String bearerToken = accessor.getFirstNativeHeader("Authorization");
		if (bearerToken == null || !bearerToken.startsWith(JwtConstants.BEARER_PREFIX)) {
			throw new MessageDeliveryException("인증이 필요합니다.");
		}

		JwtClaims claims;
		try {
			claims = jwtProvider.validateToken(bearerToken.substring(JwtConstants.BEARER_PREFIX.length()));
		} catch (BusinessException ex) {
			throw new MessageDeliveryException(ex.getMessage());
		}

		JwtAuthenticationPrincipal principal = JwtAuthenticationPrincipal.from(claims);
		if (!isAllowedWebSocketToken(principal.tokenType())) {
			throw new MessageDeliveryException("허용되지 않은 토큰 타입입니다.");
		}

		java.util.List<SimpleGrantedAuthority> authorities = new java.util.ArrayList<>();
		authorities.add(new SimpleGrantedAuthority("ROLE_" + principal.tokenType().name()));
		if (principal.tokenType() == TokenType.STAFF && principal.staffRole() != null) {
			authorities.add(new SimpleGrantedAuthority("ROLE_" + principal.staffRole()));
		}

		UsernamePasswordAuthenticationToken authentication =
			new UsernamePasswordAuthenticationToken(
				principal,
				null,
				authorities
			);
		accessor.setUser(authentication);

		return message;
	}

	private boolean isAllowedWebSocketToken(TokenType tokenType) {
		return tokenType == TokenType.TABLET || tokenType == TokenType.STAFF;
	}
}
