package com.armi.project.common.security.jwt;

import java.time.Instant;

public record JwtAuthenticationPrincipal(
	String subject,
	TokenType tokenType,
	String tabletId,
	Long patientId,
	Long bedStationId,
	Long staffId,
	String loginId,
	String staffRole,
	String jti,
	Instant expiresAt
) {

	public JwtAuthenticationPrincipal(
		String subject,
		TokenType tokenType,
		String tabletId,
		Long patientId,
		Long bedStationId,
		Long staffId,
		String loginId,
		String staffRole,
		String jti
	) {
		this(subject, tokenType, tabletId, patientId, bedStationId, staffId, loginId, staffRole, jti, null);
	}

	public static JwtAuthenticationPrincipal from(JwtClaims claims) {
		return new JwtAuthenticationPrincipal(
			claims.subject(),
			claims.tokenType(),
			claims.getStringClaim("tabletId"),
			claims.getLongClaim("patientId"),
			claims.getLongClaim("bedStationId"),
			claims.getLongClaim("staffId"),
			claims.getStringClaim("loginId"),
			claims.getStringClaim("staffRole"),
			claims.getJti(),
			claims.expiresAt()
		);
	}

	public long getRemainingSeconds() {
		if (expiresAt == null) {
			return 0L;
		}
		return Math.max(0L, expiresAt.getEpochSecond() - Instant.now().getEpochSecond());
	}
}
