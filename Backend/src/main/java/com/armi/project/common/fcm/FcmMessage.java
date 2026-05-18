package com.armi.project.common.fcm;

import java.util.Map;

import org.springframework.util.StringUtils;

public record FcmMessage(
	String token,
	Map<String, String> data
) {

	public FcmMessage {
		if (!StringUtils.hasText(token)) {
			throw new IllegalArgumentException("FCM token must not be blank.");
		}
		if (data == null) {
			throw new IllegalArgumentException("FCM data must not be null.");
		}
		data = Map.copyOf(data);
	}

	@Override
	public String toString() {
		return "FcmMessage[token=***MASKED***, dataKeys=" + data.keySet() + "]";
	}
}
