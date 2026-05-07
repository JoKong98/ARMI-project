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
		JwtProperties properties = new JwtProperties(SECRET, EXPIRATION_SECONDS, EXPIRATION_SECONDS, 604800L);
		jwtProvider = new JwtProvider(properties);
	}

	@Test
	@DisplayName("TABLET JWT를 발급한다")
	void issueTabletToken_success() {
		String token = jwtProvider.issueTabletToken("TAB-001", 1L, 1L);

		assertThat(token).isNotBlank();
	}

	@Test
	@DisplayName("TABLET 토큰은 필수 claim을 포함한다")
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
	@DisplayName("STAFF 토큰은 staffId, loginId, staffRole claim을 포함한다")
	void issueStaffToken_containsRequiredClaims() {
		String token = jwtProvider.issueStaffToken(1L, "staff01", "NURSE");

		Claims claims = parseToken(token);

		assertThat(claims.getSubject()).isEqualTo("staff01");
		assertThat(claims.get("tokenType", String.class)).isEqualTo("STAFF");
		assertThat(((Number) claims.get("staffId")).longValue()).isEqualTo(1L);
		assertThat(claims.get("loginId", String.class)).isEqualTo("staff01");
		assertThat(claims.get("staffRole", String.class)).isEqualTo("NURSE");
		assertThat(claims.getId()).isNotBlank();
	}

	@Test
	@DisplayName("검증된 토큰은 JwtClaims로 변환된다")
	void validateToken_returnsJwtClaims() {
		String token = jwtProvider.issueTabletToken("TAB-001", 1L, 1L);

		JwtClaims claims = jwtProvider.validateToken(token);

		assertThat(claims.subject()).isEqualTo("TAB-001");
		assertThat(claims.tokenType()).isEqualTo(TokenType.TABLET);
		assertThat(claims.getStringClaim("tabletId")).isEqualTo("TAB-001");
		assertThat(claims.getLongClaim("patientId")).isEqualTo(1L);
	}

	@Test
	@DisplayName("STAFF token exposes standard jti through JwtClaims")
	void validateStaffToken_returnsStandardJti() {
		String token = jwtProvider.issueStaffToken(1L, "staff01", "NURSE");

		Claims rawClaims = parseToken(token);
		JwtClaims claims = jwtProvider.validateToken(token);

		assertThat(rawClaims.getId()).isNotBlank();
		assertThat(claims.getJti()).isEqualTo(rawClaims.getId());
		assertThat(claims.getRemainingSeconds()).isPositive();
	}

	@Test
	@DisplayName("TABLET 토큰 만료 시간은 설정 값을 따른다")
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
