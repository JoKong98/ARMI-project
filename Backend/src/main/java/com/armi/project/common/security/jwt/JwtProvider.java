package com.armi.project.common.security.jwt;

import com.armi.project.common.exception.AuthErrorCode;
import com.armi.project.common.exception.BusinessException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.util.Date;

@Component
@RequiredArgsConstructor
public class JwtProvider {

	private final JwtProperties jwtProperties;

	public String issueTabletToken(String tabletId, Long patientId, Long bedStationId) {
		try {
			SecretKey key = Keys.hmacShaKeyFor(jwtProperties.secret().getBytes(StandardCharsets.UTF_8));
			Date now = new Date();
			Date expiration = new Date(now.getTime() + jwtProperties.tabletExpirationSeconds() * 1000L);

			return Jwts.builder()
				.subject(tabletId)
				.claim("tokenType", TokenType.TABLET.name())
				.claim("tabletId", tabletId)
				.claim("patientId", patientId)
				.claim("bedStationId", bedStationId)
				.issuedAt(now)
				.expiration(expiration)
				.signWith(key, Jwts.SIG.HS256)
				.compact();
		} catch (Exception e) {
			throw new BusinessException(AuthErrorCode.TOKEN_ISSUE_FAILED);
		}
	}
}
