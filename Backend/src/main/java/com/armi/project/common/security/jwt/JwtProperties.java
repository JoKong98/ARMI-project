package com.armi.project.common.security.jwt;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.jwt")
public record JwtProperties(
	String secret,
	long tabletExpirationSeconds,
	long staffExpirationSeconds,
	long staffRefreshExpirationSeconds
) {
}
