package com.armi.project.common.security.jwt;

public record JwtAuthenticationPrincipal(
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
			claims.getJti()
		);
	}
}
