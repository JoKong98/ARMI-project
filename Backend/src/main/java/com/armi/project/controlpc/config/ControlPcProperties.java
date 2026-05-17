package com.armi.project.controlpc.config;

import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.control-pc")
public record ControlPcProperties(
	String address,
	Duration connectTimeout,
	String robotId,
	long missionTimeoutMs,
	Grpc grpc
) {

	public ControlPcProperties {
		if (missionTimeoutMs <= 0) {
			missionTimeoutMs = 120000L;
		}
	}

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
