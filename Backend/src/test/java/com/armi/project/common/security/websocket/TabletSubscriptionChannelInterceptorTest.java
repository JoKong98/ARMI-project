package com.armi.project.common.security.websocket;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.MessageDeliveryException;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;

import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;

class TabletSubscriptionChannelInterceptorTest {

	private final TabletSubscriptionChannelInterceptor interceptor = new TabletSubscriptionChannelInterceptor();
	private final MessageChannel channel = Mockito.mock(MessageChannel.class);

	@Test
	@DisplayName("같은 tabletId tablet topic 구독은 허용된다")
	void subscribe_sameTabletId_allows() {
		Message<byte[]> message = buildSubscribeMessage("/topic/tablets/TAB-001", authentication("TAB-001"));

		Message<?> result = interceptor.preSend(message, channel);

		StompHeaderAccessor accessor = MessageHeaderAccessor.getAccessor(result, StompHeaderAccessor.class);
		assertThat(accessor.getDestination()).isEqualTo("/topic/tablets/TAB-001");
	}

	@Test
	@DisplayName("같은 tabletId session topic 구독은 허용된다")
	void subscribe_session_sameTabletId_allows() {
		Message<byte[]> message = buildSubscribeMessage("/topic/tablets/TAB-001/sessions/3001", authentication("TAB-001"));

		Message<?> result = interceptor.preSend(message, channel);

		StompHeaderAccessor accessor = MessageHeaderAccessor.getAccessor(result, StompHeaderAccessor.class);
		assertThat(accessor.getDestination()).isEqualTo("/topic/tablets/TAB-001/sessions/3001");
	}

	@Test
	@DisplayName("같은 tabletId nurse call topic 구독은 허용된다")
	void subscribe_nurseCall_sameTabletId_allows() {
		Message<byte[]> message = buildSubscribeMessage("/topic/tablets/TAB-001/nurse-calls/9001", authentication("TAB-001"));

		Message<?> result = interceptor.preSend(message, channel);

		StompHeaderAccessor accessor = MessageHeaderAccessor.getAccessor(result, StompHeaderAccessor.class);
		assertThat(accessor.getDestination()).isEqualTo("/topic/tablets/TAB-001/nurse-calls/9001");
	}

	@Test
	@DisplayName("다른 tabletId tablet topic 구독은 차단된다")
	void subscribe_otherTabletId_throws() {
		Message<byte[]> message = buildSubscribeMessage("/topic/tablets/TAB-002", authentication("TAB-001"));

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(MessageDeliveryException.class)
			.hasMessageContaining("TABLET_CHANNEL_FORBIDDEN");
	}

	@Test
	@DisplayName("다른 tabletId nurse call topic 구독은 차단된다")
	void subscribe_nurseCall_otherTabletId_throws() {
		Message<byte[]> message = buildSubscribeMessage("/topic/tablets/TAB-002/nurse-calls/9001", authentication("TAB-001"));

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(MessageDeliveryException.class)
			.hasMessageContaining("TABLET_CHANNEL_FORBIDDEN");
	}

	@Test
	@DisplayName("인증이 없으면 tablet topic 구독은 차단된다")
	void subscribe_withoutAuthentication_throws() {
		Message<byte[]> message = buildSubscribeMessage("/topic/tablets/TAB-001", null);

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(MessageDeliveryException.class)
			.hasMessageContaining("인증이 필요합니다.");
	}

	@Test
	@DisplayName("tablet topic이 아니면 기존 정책대로 통과시킨다")
	void subscribe_nonTabletTopic_passesThrough() {
		Message<byte[]> message = buildSubscribeMessage("/topic/missions/5001", authentication("TAB-001"));

		assertThat(interceptor.preSend(message, channel)).isSameAs(message);
	}

	private Message<byte[]> buildSubscribeMessage(String destination, UsernamePasswordAuthenticationToken authentication) {
		StompHeaderAccessor accessor = StompHeaderAccessor.create(StompCommand.SUBSCRIBE);
		accessor.setDestination(destination);
		accessor.setUser(authentication);
		accessor.setLeaveMutable(true);
		return MessageBuilder.createMessage(new byte[0], accessor.getMessageHeaders());
	}

	private UsernamePasswordAuthenticationToken authentication(String tabletId) {
		JwtAuthenticationPrincipal principal = new JwtAuthenticationPrincipal(
			tabletId,
			TokenType.TABLET,
			tabletId,
			101L,
			12L,
			null,
			null,
			null,
			null
		);
		return new UsernamePasswordAuthenticationToken(principal, null);
	}
}
