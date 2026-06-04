package com.armi.project.agent.config;

import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.agent")
public record AgentProperties(
	String baseUrl,
	String memoryBaseUrl,
	String outboundToken,
	String inboundToken,
	String memoryPath,
	Duration connectTimeout,
	Duration readTimeout
) {

	private static final String DEFAULT_MEMORY_PATH = "/internal/api/v1/agent/memory/session";

	public AgentProperties {
		memoryBaseUrl = memoryBaseUrl == null || memoryBaseUrl.isBlank() ? baseUrl : memoryBaseUrl;
		memoryPath = memoryPath == null || memoryPath.isBlank() ? DEFAULT_MEMORY_PATH : memoryPath;
	}
}
