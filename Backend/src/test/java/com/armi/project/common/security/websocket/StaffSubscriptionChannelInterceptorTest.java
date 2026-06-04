package com.armi.project.common.security.websocket;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;

class StaffSubscriptionChannelInterceptorTest {

	private final StaffSubscriptionChannelInterceptor interceptor = new StaffSubscriptionChannelInterceptor();
	private final MessageChannel channel = Mockito.mock(MessageChannel.class);

	@Test
	@DisplayName("STAFF principal로 /topic/staff/nurse-calls 구독 성공")
	void subscribe_nurseCalls_withStaffToken_allows() {
		Message<byte[]> message = buildSubscribeMessage("/topic/staff/nurse-calls", staffAuthentication());

		Message<?> result = interceptor.preSend(message, channel);

		StompHeaderAccessor accessor = MessageHeaderAccessor.getAccessor(result, StompHeaderAccessor.class);
		assertThat(accessor.getDestination()).isEqualTo("/topic/staff/nurse-calls");
	}

	@Test
	@DisplayName("STAFF principal로 /topic/staff/inquiries 구독 성공")
	void subscribe_inquiries_withStaffToken_allows() {
		Message<byte[]> message = buildSubscribeMessage("/topic/staff/inquiries", staffAuthentication());

		Message<?> result = interceptor.preSend(message, channel);

		StompHeaderAccessor accessor = MessageHeaderAccessor.getAccessor(result, StompHeaderAccessor.class);
		assertThat(accessor.getDestination()).isEqualTo("/topic/staff/inquiries");
	}

	@Test
	@DisplayName("STAFF principal로 /topic/staff/robots 구독 성공")
	void subscribe_robots_withStaffToken_allows() {
		Message<byte[]> message = buildSubscribeMessage("/topic/staff/robots", staffAuthentication());

		Message<?> result = interceptor.preSend(message, channel);

		StompHeaderAccessor accessor = MessageHeaderAccessor.getAccessor(result, StompHeaderAccessor.class);
		assertThat(accessor.getDestination()).isEqualTo("/topic/staff/robots");
	}

	@Test
	@DisplayName("TABLET principal로 /topic/staff/nurse-calls 구독 실패")
	void subscribe_nurseCalls_withTabletToken_throws() {
		Message<byte[]> message = buildSubscribeMessage("/topic/staff/nurse-calls", tabletAuthentication());

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(WebSocketSubscriptionException.class)
			.hasFieldOrPropertyWithValue("errorCode", WebSocketErrorCode.WS_UNAUTHORIZED);
	}

	@Test
	@DisplayName("TABLET principal로 /topic/staff/inquiries 구독 실패")
	void subscribe_inquiries_withTabletToken_throws() {
		Message<byte[]> message = buildSubscribeMessage("/topic/staff/inquiries", tabletAuthentication());

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(WebSocketSubscriptionException.class)
			.hasFieldOrPropertyWithValue("errorCode", WebSocketErrorCode.WS_UNAUTHORIZED);
	}

	@Test
	@DisplayName("인증 principal 없이 /topic/staff/nurse-calls 구독 실패")
	void subscribe_nurseCalls_withoutAuthentication_throws() {
		Message<byte[]> message = buildSubscribeMessage("/topic/staff/nurse-calls", null);

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(WebSocketSubscriptionException.class)
			.hasFieldOrPropertyWithValue("errorCode", WebSocketErrorCode.WS_UNAUTHORIZED);
	}

	@Test
	@DisplayName("인증 principal 없이 /topic/staff/inquiries 구독 실패")
	void subscribe_inquiries_withoutAuthentication_throws() {
		Message<byte[]> message = buildSubscribeMessage("/topic/staff/inquiries", null);

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(WebSocketSubscriptionException.class)
			.hasFieldOrPropertyWithValue("errorCode", WebSocketErrorCode.WS_UNAUTHORIZED);
	}

	@Test
	@DisplayName("TokenType은 STAFF이지만 staffId가 없으면 구독 실패")
	void subscribe_nurseCalls_withStaffTokenWithoutStaffId_throws() {
		JwtAuthenticationPrincipal principal = new JwtAuthenticationPrincipal(
			"nurse01", TokenType.STAFF, null, null, null, null, "nurse01", "NURSE", "jti"
		);
		UsernamePasswordAuthenticationToken auth = new UsernamePasswordAuthenticationToken(principal, null);
		Message<byte[]> message = buildSubscribeMessage("/topic/staff/nurse-calls", auth);

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(WebSocketSubscriptionException.class)
			.hasFieldOrPropertyWithValue("errorCode", WebSocketErrorCode.WS_UNAUTHORIZED);
	}

	@Test
	@DisplayName("destination이 null이면 검증 없이 통과")
	void subscribe_nullDestination_passesThrough() {
		Message<byte[]> message = buildSubscribeMessage(null, staffAuthentication());

		assertThat(interceptor.preSend(message, channel)).isSameAs(message);
	}

	@Test
	@DisplayName("미정의된 staff 하위 topic은 STAFF principal도 구독 실패")
	void subscribe_undefinedStaffTopic_withStaffToken_throws() {
		Message<byte[]> message = buildSubscribeMessage("/topic/staff/unknown", staffAuthentication());

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(WebSocketSubscriptionException.class)
			.hasFieldOrPropertyWithValue("errorCode", WebSocketErrorCode.WS_UNAUTHORIZED);
	}

	@Test
	@DisplayName("미정의된 staff 하위 topic은 TABLET principal도 구독 실패")
	void subscribe_undefinedStaffTopic_withTabletToken_throws() {
		Message<byte[]> message = buildSubscribeMessage("/topic/staff/unknown", tabletAuthentication());

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(WebSocketSubscriptionException.class)
			.hasFieldOrPropertyWithValue("errorCode", WebSocketErrorCode.WS_UNAUTHORIZED);
	}

	@Test
	@DisplayName("미정의된 staff 하위 topic은 인증 없이도 구독 실패")
	void subscribe_undefinedStaffTopic_withoutAuthentication_throws() {
		Message<byte[]> message = buildSubscribeMessage("/topic/staff/unknown", null);

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(WebSocketSubscriptionException.class)
			.hasFieldOrPropertyWithValue("errorCode", WebSocketErrorCode.WS_UNAUTHORIZED);
	}

	@Test
	@DisplayName("staff topic이 아닌 destination은 검증 없이 통과")
	void subscribe_nonStaffTopic_passesThrough() {
		Message<byte[]> message = buildSubscribeMessage("/topic/missions/5001", tabletAuthentication());

		assertThat(interceptor.preSend(message, channel)).isSameAs(message);
	}

	@Test
	@DisplayName("CONNECT 또는 SEND 등 SUBSCRIBE가 아닌 command는 검증 없이 통과")
	void nonSubscribeCommand_passesThrough() {
		StompHeaderAccessor accessor = StompHeaderAccessor.create(StompCommand.CONNECT);
		accessor.setLeaveMutable(true);
		Message<byte[]> message = MessageBuilder.createMessage(new byte[0], accessor.getMessageHeaders());

		Message<?> result = interceptor.preSend(message, channel);

		assertThat(result).isSameAs(message);
	}

	private Message<byte[]> buildSubscribeMessage(String destination, UsernamePasswordAuthenticationToken authentication) {
		StompHeaderAccessor accessor = StompHeaderAccessor.create(StompCommand.SUBSCRIBE);
		accessor.setDestination(destination);
		accessor.setUser(authentication);
		accessor.setLeaveMutable(true);
		return MessageBuilder.createMessage(new byte[0], accessor.getMessageHeaders());
	}

	private UsernamePasswordAuthenticationToken staffAuthentication() {
		JwtAuthenticationPrincipal principal = new JwtAuthenticationPrincipal(
			"nurse01",
			TokenType.STAFF,
			null,
			null,
			null,
			1L,
			"nurse01",
			"NURSE",
			"jti"
		);
		return new UsernamePasswordAuthenticationToken(principal, null);
	}

	private UsernamePasswordAuthenticationToken tabletAuthentication() {
		JwtAuthenticationPrincipal principal = new JwtAuthenticationPrincipal(
			"TAB-001",
			TokenType.TABLET,
			"TAB-001",
			101L,
			12L,
			null,
			null,
			null,
			"jti"
		);
		return new UsernamePasswordAuthenticationToken(principal, null);
	}
}
