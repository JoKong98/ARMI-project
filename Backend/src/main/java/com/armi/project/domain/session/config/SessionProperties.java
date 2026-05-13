package com.armi.project.domain.session.config;

import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.session")
public record SessionProperties(
	Duration idleTimeout,
	Duration absoluteTimeout,
	Duration cleanupInterval,
	boolean cleanupEnabled
) {

	public SessionProperties {
		idleTimeout = idleTimeout == null ? Duration.ofMinutes(15) : idleTimeout;
		absoluteTimeout = absoluteTimeout == null ? Duration.ofHours(12) : absoluteTimeout;
		cleanupInterval = cleanupInterval == null ? Duration.ofMinutes(5) : cleanupInterval;
	}
}
