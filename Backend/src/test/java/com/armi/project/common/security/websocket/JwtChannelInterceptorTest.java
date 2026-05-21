package com.armi.project.common.security.websocket;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.JwtClaims;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.common.security.jwt.TokenType;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.MessageDeliveryException;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;

@ExtendWith(MockitoExtension.class)
class JwtChannelInterceptorTest {

	@InjectMocks
	private JwtChannelInterceptor interceptor;

	@Mock
	private JwtProvider jwtProvider;

	@Mock
	private MessageChannel channel;

	private JwtClaims tabletClaims;
	private JwtClaims staffClaims;

	@BeforeEach
	void setUp() {
		tabletClaims = new JwtClaims(
			"TAB-001",
			TokenType.TABLET,
			Map.of("tokenType", "TABLET", "tabletId", "TAB-001", "patientId", 1L, "bedStationId", 1L)
		);
		staffClaims = new JwtClaims(
			"nurse01",
			TokenType.STAFF,
			Map.of("tokenType", "STAFF", "staffId", 1L, "loginId", "nurse01", "staffRole", "NURSE")
		);
	}

	@Test
	@DisplayName("유효한 TABLET JWT로 CONNECT 시 Principal이 설정된다")
	void connect_withValidTabletToken_setsUserPrincipal() {
		Message<byte[]> message = buildConnectMessage("Bearer valid-token");
		given(jwtProvider.validateToken("valid-token")).willReturn(tabletClaims);

		Message<?> result = interceptor.preSend(message, channel);

		StompHeaderAccessor accessor = MessageHeaderAccessor.getAccessor(result, StompHeaderAccessor.class);
		assertThat(accessor.getUser()).isInstanceOf(UsernamePasswordAuthenticationToken.class);
		UsernamePasswordAuthenticationToken auth = (UsernamePasswordAuthenticationToken) accessor.getUser();
		assertThat(auth.getAuthorities())
			.extracting("authority")
			.containsExactly("ROLE_TABLET");
	}

	@Test
	@DisplayName("유효한 STAFF JWT로 CONNECT 시 Principal이 설정된다")
	void connect_withValidStaffToken_setsUserPrincipal() {
		Message<byte[]> message = buildConnectMessage("Bearer staff-token");
		given(jwtProvider.validateToken("staff-token")).willReturn(staffClaims);

		Message<?> result = interceptor.preSend(message, channel);

		StompHeaderAccessor accessor = MessageHeaderAccessor.getAccessor(result, StompHeaderAccessor.class);
		assertThat(accessor.getUser()).isInstanceOf(UsernamePasswordAuthenticationToken.class);
		UsernamePasswordAuthenticationToken auth = (UsernamePasswordAuthenticationToken) accessor.getUser();
		assertThat(auth.getAuthorities())
			.extracting("authority")
			.containsExactlyInAnyOrder("ROLE_STAFF", "ROLE_NURSE");
			
		JwtAuthenticationPrincipal principal = (JwtAuthenticationPrincipal) auth.getPrincipal();
		assertThat(principal.tokenType()).isEqualTo(TokenType.STAFF);
		assertThat(principal.staffId()).isEqualTo(1L);
		assertThat(principal.loginId()).isEqualTo("nurse01");
		assertThat(principal.staffRole()).isEqualTo("NURSE");
	}

	@Test
	@DisplayName("Authorization 헤더가 없으면 MessageDeliveryException이 발생한다")
	void connect_withoutAuthorizationHeader_throwsMessageDeliveryException() {
		Message<byte[]> message = buildConnectMessage(null);

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(MessageDeliveryException.class)
			.hasMessageContaining("인증이 필요합니다.");
	}

	@Test
	@DisplayName("Authorization 헤더가 Bearer로 시작하지 않으면 MessageDeliveryException이 발생한다")
	void connect_withInvalidAuthorizationPrefix_throwsMessageDeliveryException() {
		Message<byte[]> message = buildConnectMessage("Token some-token");

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(MessageDeliveryException.class)
			.hasMessageContaining("인증이 필요합니다.");
	}

	@Test
	@DisplayName("staffRole이 없는 STAFF JWT로 CONNECT 시 ROLE_STAFF만 부여된다")
	void connect_withStaffTokenWithoutRole_setsUserPrincipalWithOnlyRoleStaff() {
		JwtClaims staffClaimsWithoutRole = new JwtClaims(
			"nurse02",
			TokenType.STAFF,
			Map.of("tokenType", "STAFF", "staffId", 2L, "loginId", "nurse02")
		);
		Message<byte[]> message = buildConnectMessage("Bearer staff-token-no-role");
		given(jwtProvider.validateToken("staff-token-no-role")).willReturn(staffClaimsWithoutRole);

		Message<?> result = interceptor.preSend(message, channel);

		StompHeaderAccessor accessor = MessageHeaderAccessor.getAccessor(result, StompHeaderAccessor.class);
		UsernamePasswordAuthenticationToken auth = (UsernamePasswordAuthenticationToken) accessor.getUser();
		assertThat(auth.getAuthorities())
			.extracting("authority")
			.containsExactly("ROLE_STAFF");
	}

	@Test
	@DisplayName("유효하지 않은 JWT로 CONNECT 시 MessageDeliveryException이 발생한다")
	void connect_withInvalidToken_throwsMessageDeliveryException() {
		Message<byte[]> message = buildConnectMessage("Bearer invalid-token");
		given(jwtProvider.validateToken("invalid-token")).willThrow(BusinessException.class);

		assertThatThrownBy(() -> interceptor.preSend(message, channel))
			.isInstanceOf(MessageDeliveryException.class);
	}

	@Test
	@DisplayName("CONNECT 이 아닌 SUBSCRIBE 명령은 검증 없이 통과한다")
	void nonConnectCommand_passesThrough() {
		StompHeaderAccessor accessor = StompHeaderAccessor.create(StompCommand.SUBSCRIBE);
		accessor.setLeaveMutable(true);
		Message<byte[]> message = MessageBuilder.createMessage(new byte[0], accessor.getMessageHeaders());

		Message<?> result = interceptor.preSend(message, channel);

		assertThat(result).isSameAs(message);
	}

	private Message<byte[]> buildConnectMessage(String authorizationHeader) {
		StompHeaderAccessor accessor = StompHeaderAccessor.create(StompCommand.CONNECT);
		if (authorizationHeader != null) {
			accessor.addNativeHeader("Authorization", authorizationHeader);
		}
		accessor.setLeaveMutable(true);
		return MessageBuilder.createMessage(new byte[0], accessor.getMessageHeaders());
	}
}
