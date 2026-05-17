package com.armi.project.controlpc.service;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

@Component
public class RobotMissionFailureLogGate {

	private static final long MISSIONLESS_HW_ERROR_WINDOW_MS = 60000L;
	private static final long NO_ACTIVE_MISSION_WINDOW_MS = 60000L;
	private static final long SIDE_EFFECT_FAILURE_WINDOW_MS = 30000L;
	private static final long WEBSOCKET_FAILURE_WINDOW_MS = 30000L;
	private static final long DB_TRANSITION_FAILURE_WINDOW_MS = 30000L;
	private static final long SCHEDULER_SCAN_FAILURE_WINDOW_MS = 60000L;

	private final ConcurrentMap<LogKey, Long> lastLoggedAtByKey = new ConcurrentHashMap<>();

	public boolean shouldLogMissionlessHwError(String robotId, String errorCode, long nowMs) {
		return shouldLog(
			new LogKey(LogScope.MISSIONLESS_HW_ERROR, normalize(robotId), normalize(errorCode), null, null),
			nowMs,
			MISSIONLESS_HW_ERROR_WINDOW_MS
		);
	}

	public boolean shouldLogNoActiveMissionForHwError(String robotId, String errorCode, long nowMs) {
		return shouldLog(
			new LogKey(LogScope.NO_ACTIVE_MISSION_FOR_HW_ERROR, normalize(robotId), normalize(errorCode), null, null),
			nowMs,
			NO_ACTIVE_MISSION_WINDOW_MS
		);
	}

	public boolean shouldLogSideEffectFailure(String operation, String key, long nowMs) {
		return shouldLog(
			new LogKey(LogScope.SIDE_EFFECT_FAILURE, normalize(operation), normalize(key), null, null),
			nowMs,
			SIDE_EFFECT_FAILURE_WINDOW_MS
		);
	}

	public boolean shouldLogWebSocketFailure(String destinationType, Long missionId, String eventType, long nowMs) {
		return shouldLog(
			new LogKey(LogScope.WEBSOCKET_FAILURE, normalize(destinationType), normalize(eventType), missionId, null),
			nowMs,
			WEBSOCKET_FAILURE_WINDOW_MS
		);
	}

	public boolean shouldLogDbTransitionFailure(Long missionId, String source, long nowMs) {
		return shouldLog(
			new LogKey(LogScope.DB_TRANSITION_FAILURE, normalize(source), null, missionId, null),
			nowMs,
			DB_TRANSITION_FAILURE_WINDOW_MS
		);
	}

	public boolean shouldLogSchedulerScanFailure(long nowMs) {
		return shouldLog(
			new LogKey(LogScope.SCHEDULER_SCAN_FAILURE, "robot_mission_timeout", null, null, null),
			nowMs,
			SCHEDULER_SCAN_FAILURE_WINDOW_MS
		);
	}

	private boolean shouldLog(LogKey key, long nowMs, long windowMs) {
		Long lastLoggedAt = lastLoggedAtByKey.get(key);
		if (lastLoggedAt != null && nowMs - lastLoggedAt < windowMs) {
			return false;
		}
		lastLoggedAtByKey.put(key, nowMs);
		return true;
	}

	private String normalize(String value) {
		return StringUtils.hasText(value) ? value.trim() : null;
	}

	private enum LogScope {
		MISSIONLESS_HW_ERROR,
		NO_ACTIVE_MISSION_FOR_HW_ERROR,
		SIDE_EFFECT_FAILURE,
		WEBSOCKET_FAILURE,
		DB_TRANSITION_FAILURE,
		SCHEDULER_SCAN_FAILURE
	}

	private record LogKey(
		LogScope scope,
		String primary,
		String secondary,
		Long missionId,
		String extra
	) {
	}
}
