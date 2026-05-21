package com.armi.project.common.websocket.destination;

import org.springframework.util.StringUtils;

public final class WebSocketDestinations {

	private static final String TOPIC_PREFIX = "/topic";

	private WebSocketDestinations() {
	}

	public static String tablet(String tabletId) {
		if (!StringUtils.hasText(tabletId)) {
			throw new IllegalArgumentException("tabletId must not be null or blank");
		}
		return TOPIC_PREFIX + "/tablets/" + tabletId;
	}

	public static String tabletSession(String tabletId, Long sessionId) {
		if (!StringUtils.hasText(tabletId)) {
			throw new IllegalArgumentException("tabletId must not be null or blank");
		}
		if (sessionId == null) {
			throw new IllegalArgumentException("sessionId must not be null");
		}
		return TOPIC_PREFIX + "/tablets/" + tabletId + "/sessions/" + sessionId;
	}

	public static String mission(Long missionId) {
		if (missionId == null) {
			throw new IllegalArgumentException("missionId must not be null");
		}
		return TOPIC_PREFIX + "/missions/" + missionId;
	}

	public static String staffNurseCalls() {
		return TOPIC_PREFIX + "/staff/nurse-calls";
	}

	public static String staffInquiries() {
		return TOPIC_PREFIX + "/staff/inquiries";
	}

	public static String staffRobots() {
		return TOPIC_PREFIX + "/staff/robots";
	}

	public static String tabletNurseCall(String tabletId, Long nurseCallId) {
		if (!StringUtils.hasText(tabletId)) {
			throw new IllegalArgumentException("tabletId must not be null or blank");
		}
		if (nurseCallId == null) {
			throw new IllegalArgumentException("nurseCallId must not be null");
		}
		return TOPIC_PREFIX + "/tablets/" + tabletId + "/nurse-calls/" + nurseCallId;
	}
}
