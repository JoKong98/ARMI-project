package com.armi.project.agent.config;

import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.agent")
public record AgentProperties(
	String baseUrl,
	String outboundToken,
	String inboundToken,
	Duration connectTimeout,
	Duration readTimeout
) {
}
