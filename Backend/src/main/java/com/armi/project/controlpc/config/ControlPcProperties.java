package com.armi.project.controlpc.config;

import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.control-pc")
public record ControlPcProperties(
	String address,
	Duration connectTimeout,
	String robotId,
	Grpc grpc
) {

	public record Grpc(
		Auth auth,
		long timestampCorrectionMs
	) {
	}

	public record Auth(
		boolean enabled,
		String token
	) {
	}
}
