package com.armi.project.common.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.tablet-setup")
public record TabletSetupProperties(
	String setupPassword
) {
}
