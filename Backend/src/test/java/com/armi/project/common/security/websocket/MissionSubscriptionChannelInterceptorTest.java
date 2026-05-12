package com.armi.project.common.security.websocket;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.BDDMockito.given;

import java.util.Collections;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.messaging.Message;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;

import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.mission.repository.MissionRepository;

@ExtendWith(MockitoExtension.class)
class MissionSubscriptionChannelInterceptorTest {

	@Mock
	private MissionRepository missionRepository;

	@InjectMocks
	private MissionSubscriptionChannelInterceptor interceptor;

	private Message<?> createSubscribeMessage(String destination, JwtAuthenticationPrincipal principal) {
		StompHeaderAccessor accessor = StompHeaderAccessor.create(StompCommand.SUBSCRIBE);
		accessor.setDestination(destination);
		if (principal != null) {
			UsernamePasswordAuthenticationToken auth = new UsernamePasswordAuthenticationToken(principal, null, Collections.emptyList());
			accessor.setUser(auth);
		}
		return MessageBuilder.createMessage(new byte[0], accessor.getMessageHeaders());
	}

	@Test
	@DisplayName("인증된 tabletId와 미션 소유 tabletId가 같으면 구독 통과")
	void testPreSend_Permit_WhenTabletIdMatches() {
		// given
		JwtAuthenticationPrincipal principal = new JwtAuthenticationPrincipal("subject", TokenType.TABLET, "TAB-01", 101L, null, null, null, "TABLET", "jti");
		Message<?> message = createSubscribeMessage("/topic/missions/5001", principal);
		
		given(missionRepository.findSessionTabletIdByMissionId(5001L))
			.willReturn(Optional.of("TAB-01"));

		// when
		Message<?> result = interceptor.preSend(message, null);

		// then
		assertThat(result).isNotNull();
	}

	@Test
	@DisplayName("인증된 tabletId와 미션 소유 tabletId가 다르면 예외 발생 (MISSION_CHANNEL_FORBIDDEN)")
	void testPreSend_Forbidden_WhenTabletIdDiffers() {
		// given
		JwtAuthenticationPrincipal principal = new JwtAuthenticationPrincipal("subject", TokenType.TABLET, "TAB-02", 102L, null, null, null, "TABLET", "jti");
		Message<?> message = createSubscribeMessage("/topic/missions/5001", principal);
		
		given(missionRepository.findSessionTabletIdByMissionId(5001L))
			.willReturn(Optional.of("TAB-01"));

		// when & then
		assertThatThrownBy(() -> interceptor.preSend(message, null))
			.isInstanceOf(WebSocketSubscriptionException.class)
			.hasFieldOrPropertyWithValue("errorCode", WebSocketErrorCode.MISSION_CHANNEL_FORBIDDEN);
	}

	@Test
	@DisplayName("해당 missionId가 존재하지 않으면 예외 발생 (MISSION_CHANNEL_NOT_FOUND)")
	void testPreSend_NotFound_WhenMissionDoesNotExist() {
		// given
		JwtAuthenticationPrincipal principal = new JwtAuthenticationPrincipal("subject", TokenType.TABLET, "TAB-01", 101L, null, null, null, "TABLET", "jti");
		Message<?> message = createSubscribeMessage("/topic/missions/5001", principal);
		
		given(missionRepository.findSessionTabletIdByMissionId(5001L))
			.willReturn(Optional.empty());

		// when & then
		assertThatThrownBy(() -> interceptor.preSend(message, null))
			.isInstanceOf(WebSocketSubscriptionException.class)
			.hasFieldOrPropertyWithValue("errorCode", WebSocketErrorCode.MISSION_CHANNEL_NOT_FOUND);
	}

	@Test
	@DisplayName("인증 정보가 없으면 예외 발생 (WS_UNAUTHORIZED)")
	void testPreSend_Unauthorized_WhenNotAuthenticated() {
		// given
		Message<?> message = createSubscribeMessage("/topic/missions/5001", null);

		// when & then
		assertThatThrownBy(() -> interceptor.preSend(message, null))
			.isInstanceOf(WebSocketSubscriptionException.class)
			.hasFieldOrPropertyWithValue("errorCode", WebSocketErrorCode.WS_UNAUTHORIZED);
	}

	@Test
	@DisplayName("/topic/missions/{missionId} 이외의 목적지는 검증 없이 통과")
	void testPreSend_Pass_WhenDestinationIsOther() {
		// given
		Message<?> message = createSubscribeMessage("/topic/other/123", null);

		// when
		Message<?> result = interceptor.preSend(message, null);

		// then
		assertThat(result).isNotNull();
	}
}
