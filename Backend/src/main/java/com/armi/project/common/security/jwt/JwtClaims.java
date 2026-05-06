package com.armi.project.common.security.jwt;

import java.util.Map;

public record JwtClaims(
	String subject,
	TokenType tokenType,
	Map<String, Object> claims
) {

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
		return getStringClaim("jti");
	}
}
