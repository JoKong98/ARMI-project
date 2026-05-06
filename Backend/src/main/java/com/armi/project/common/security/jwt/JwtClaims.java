package com.armi.project.common.security.jwt;

import java.time.Instant;
import java.util.Map;

public record JwtClaims(
	String subject,
	TokenType tokenType,
	Map<String, Object> claims,
	String jti,
	Instant expiresAt
) {

	public JwtClaims(String subject, TokenType tokenType, Map<String, Object> claims) {
		this(subject, tokenType, claims, null, null);
	}

	public String getStringClaim(String name) {
		Object value = claims.get(name);
		return value == null ? null : value.toString();
	}

	public Long getLongClaim(String name) {
		Object value = claims.get(name);
		if (value instanceof Number number) {
			return number.longValue();
		}
		if (value instanceof String stringValue) {
			return Long.parseLong(stringValue);
		}
		return null;
	}

	public String getJti() {
		return jti;
	}

	public long getRemainingSeconds() {
		if (expiresAt == null) {
			return 0L;
		}
		return Math.max(0L, expiresAt.getEpochSecond() - Instant.now().getEpochSecond());
	}
}
