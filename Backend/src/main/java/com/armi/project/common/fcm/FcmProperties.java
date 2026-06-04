package com.armi.project.common.fcm;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.fcm")
public record FcmProperties(
	boolean enabled,
	String credentialsPath
) {

	boolean hasCredentialsPath() {
		return credentialsPath != null && !credentialsPath.isBlank();
	}
}
