package com.armi.project.common.security.jwt;

import com.armi.project.common.exception.AuthErrorCode;
import com.armi.project.common.exception.BusinessException;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import jakarta.annotation.PostConstruct;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

@Component
@RequiredArgsConstructor
public class JwtProvider {

	private final JwtProperties jwtProperties;

	@PostConstruct
	public void validateSecret() {
		int byteLength = jwtProperties.secret().getBytes(StandardCharsets.UTF_8).length;
		if (byteLength < 32) {
			throw new IllegalStateException(
				"JWT secret is too short: " + byteLength + " bytes. HS256 requires at least 32 bytes. " +
				"Set a sufficiently long JWT_SECRET environment variable."
			);
		}
	}

	public String issueTabletToken(String tabletId, Long patientId, Long bedStationId) {
		Map<String, Object> claims = new HashMap<>();
		claims.put("tokenType", TokenType.TABLET.name());
		claims.put("tabletId", tabletId);
		claims.put("patientId", patientId);
		claims.put("bedStationId", bedStationId);

		return issueToken(tabletId, claims, jwtProperties.tabletExpirationSeconds());
	}

	public String issueStaffToken(Long staffId, String loginId, String staffRole) {
		Map<String, Object> claims = new HashMap<>();
		claims.put("tokenType", TokenType.STAFF.name());
		claims.put("staffId", staffId);
		claims.put("loginId", loginId);
		claims.put("staffRole", staffRole);

		return issueToken(loginId, claims, jwtProperties.staffExpirationSeconds(), UUID.randomUUID().toString());
	}

	public long getStaffExpirationSeconds() {
		return jwtProperties.staffExpirationSeconds();
	}

	public long getStaffRefreshExpirationSeconds() {
		return jwtProperties.staffRefreshExpirationSeconds();
	}

	public JwtClaims validateToken(String token) {
		try {
			Claims claims = Jwts.parser()
				.verifyWith(getSecretKey())
				.build()
				.parseSignedClaims(token)
				.getPayload();
			TokenType tokenType = TokenType.valueOf(claims.get("tokenType", String.class));
			return new JwtClaims(
				claims.getSubject(),
				tokenType,
				Map.copyOf(claims),
				claims.getId(),
				claims.getExpiration().toInstant()
			);
		} catch (IllegalArgumentException | NullPointerException | JwtException e) {
			throw new BusinessException(AuthErrorCode.INVALID_TOKEN);
		}
	}

	private String issueToken(String subject, Map<String, Object> claims, long expirationSeconds) {
		return issueToken(subject, claims, expirationSeconds, null);
	}

	private String issueToken(String subject, Map<String, Object> claims, long expirationSeconds, String tokenId) {
		try {
			Date now = new Date();
			Date expiration = new Date(now.getTime() + expirationSeconds * 1000L);

			var builder = Jwts.builder()
				.subject(subject)
				.claims(claims)
				.issuedAt(now)
				.expiration(expiration);
			if (tokenId != null) {
				builder.id(tokenId);
			}
			return builder.signWith(getSecretKey(), Jwts.SIG.HS256)
				.compact();
		} catch (Exception e) {
			throw new BusinessException(AuthErrorCode.TOKEN_ISSUE_FAILED);
		}
	}

	private SecretKey getSecretKey() {
		return Keys.hmacShaKeyFor(jwtProperties.secret().getBytes(StandardCharsets.UTF_8));
	}
}
