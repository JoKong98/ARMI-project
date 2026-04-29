package com.armi.project.common.security.jwt;

import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;

import static org.assertj.core.api.Assertions.assertThat;

class JwtProviderTest {

	private static final String SECRET = "test-secret-key-for-unit-testing-min-32bytes!!";
	private static final long EXPIRATION_SECONDS = 86400L;

	private JwtProvider jwtProvider;

	@BeforeEach
	void setUp() {
		JwtProperties properties = new JwtProperties(SECRET, EXPIRATION_SECONDS);
		jwtProvider = new JwtProvider(properties);
	}

	@Test
	@DisplayName("TABLET 타입 JWT를 정상 발급한다")
	void issueTabletToken_success() {
		String token = jwtProvider.issueTabletToken("TAB-001", 1L, 1L);

		assertThat(token).isNotBlank();
	}

	@Test
	@DisplayName("발급된 토큰의 payload에 필수 클레임이 포함된다")
	void issueTabletToken_containsRequiredClaims() {
		String token = jwtProvider.issueTabletToken("TAB-001", 1L, 1L);

		Claims claims = parseToken(token);

		assertThat(claims.getSubject()).isEqualTo("TAB-001");
		assertThat(claims.get("tokenType", String.class)).isEqualTo("TABLET");
		assertThat(claims.get("tabletId", String.class)).isEqualTo("TAB-001");
		assertThat(((Number) claims.get("patientId")).longValue()).isEqualTo(1L);
		assertThat(((Number) claims.get("bedStationId")).longValue()).isEqualTo(1L);
	}

	@Test
	@DisplayName("발급된 토큰의 만료 시간이 tabletExpirationSeconds 후이다")
	void issueTabletToken_expirationIsCorrect() {
		String token = jwtProvider.issueTabletToken("TAB-001", 1L, 1L);

		Claims claims = parseToken(token);

		long actualExpSeconds = (claims.getExpiration().getTime() - claims.getIssuedAt().getTime()) / 1000;
		assertThat(actualExpSeconds).isEqualTo(EXPIRATION_SECONDS);
	}

	private Claims parseToken(String token) {
		SecretKey key = Keys.hmacShaKeyFor(SECRET.getBytes(StandardCharsets.UTF_8));
		return Jwts.parser()
			.verifyWith(key)
			.build()
			.parseSignedClaims(token)
			.getPayload();
	}
}
