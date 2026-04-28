package com.example.project.common.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.util.List;

@ConfigurationProperties(prefix = "app.cors")
public record CorsProperties(
	List<String> allowedOrigins,
	List<String> allowedMethods,
	List<String> allowedHeaders,
	List<String> exposedHeaders,
	boolean allowCredentials,
	long maxAge
) {

	public CorsProperties {
		allowedOrigins = allowedOrigins == null ? List.of() : List.copyOf(allowedOrigins);
		allowedMethods = allowedMethods == null ? List.of() : List.copyOf(allowedMethods);
		allowedHeaders = allowedHeaders == null ? List.of() : List.copyOf(allowedHeaders);
		exposedHeaders = exposedHeaders == null ? List.of() : List.copyOf(exposedHeaders);
	}
}
