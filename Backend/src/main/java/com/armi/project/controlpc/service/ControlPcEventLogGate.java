package com.armi.project.controlpc.service;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.controlpc.dto.ControlPcTaskEvent;

import lombok.extern.slf4j.Slf4j;

@Component
@Slf4j
public class ControlPcEventLogGate {

	private static final long LOG_THROTTLE_MS = 3000L;
	private static final Set<String> FAILED_STATUSES = Set.of("FAILED", "HW_ERROR");
	private static final Set<String> CANCELED_STATUSES = Set.of("CANCELED");
	private static final Set<String> SAFETY_STOP_STATUSES = Set.of("SAFETY_STOP");

	private final ConcurrentMap<ControlPcLogThrottleKey, Long> lastLoggedAtByKey = new ConcurrentHashMap<>();

	ControlPcLogDecision logMissionResolution(
		ControlPcTaskEvent event,
		String source,
		Long missionId
	) {
		ControlPcLogDecision decision = decideMissionResolution(event, missionId, System.currentTimeMillis());
		if (!decision.log()) {
			return decision;
		}
		if (decision.level() == LogDecisionLevel.INFO) {
			log.info(
				"Control PC missionId 해석 완료. source={}, missionId={}, controlRequestId={}, taskStatus={}",
				source,
				missionId,
				event.controlRequestId(),
				event.taskStatus()
			);
			return decision;
		}
		if (decision.level() == LogDecisionLevel.WARN) {
			log.warn(
				"Control PC missionId 해석 실패. source={}, controlRequestId={}, robotId={}, taskStatus={}",
				source,
				event.controlRequestId(),
				event.robotId(),
				event.taskStatus()
			);
			return decision;
		}
		log.debug(
			"Control PC missionId 해석 완료. source={}, missionId={}, controlRequestId={}, taskStatus={}",
			source,
			missionId,
			event.controlRequestId(),
			event.taskStatus()
		);
		return decision;
	}

	void logMissingMissionContext(ControlPcTaskEvent event, boolean resolutionWarningHandled) {
		if (isRobotIdleHeartbeat(event)) {
			return;
		}
		if (resolutionWarningHandled && shouldWarnMissingMissionContext(event)) {
			return;
		}
		ControlPcLogDecision decision = decideMissingMissionContext(event, System.currentTimeMillis());
		if (!decision.log()) {
			return;
		}
		if (decision.level() == LogDecisionLevel.WARN) {
			log.warn(
				"missionId 확인 불가: controlRequestId={}, robotId={}, taskStatus={}, mission 처리 skip",
				event.controlRequestId(),
				event.robotId(),
				event.taskStatus()
			);
			return;
		}
		log.debug(
			"missionId 확인 불가: controlRequestId={}, robotId={}, taskStatus={}, mission 처리 skip",
			event.controlRequestId(),
			event.robotId(),
			event.taskStatus()
		);
	}

	ControlPcLogDecision decideMissionResolution(ControlPcTaskEvent event, Long missionId, long nowMs) {
		if (missionId != null && isImportantTaskEvent(event)) {
			return throttledDecision(LogScope.MISSION_RESOLUTION_INFO, LogDecisionLevel.INFO, event, missionId, nowMs);
		}
		if (missionId == null && shouldWarnMissingMissionContext(event)) {
			return throttledDecision(LogScope.MISSION_RESOLUTION_FAILED, LogDecisionLevel.WARN, event, null, nowMs);
		}
		return new ControlPcLogDecision(
			LogScope.MISSION_RESOLUTION_INFO,
			LogDecisionLevel.DEBUG,
			true,
			false,
			false,
			throttleKey(LogScope.MISSION_RESOLUTION_INFO, event, missionId)
		);
	}

	ControlPcLogDecision decideMissingMissionContext(ControlPcTaskEvent event, long nowMs) {
		LogDecisionLevel level = shouldWarnMissingMissionContext(event) ? LogDecisionLevel.WARN : LogDecisionLevel.DEBUG;
		if (level == LogDecisionLevel.DEBUG) {
			return new ControlPcLogDecision(
				LogScope.MISSING_MISSION_CONTEXT,
				level,
				true,
				false,
				false,
				throttleKey(LogScope.MISSING_MISSION_CONTEXT, event, event.missionId())
			);
		}
		return throttledDecision(LogScope.MISSING_MISSION_CONTEXT, level, event, event.missionId(), nowMs);
	}

	private ControlPcLogDecision throttledDecision(
		LogScope scope,
		LogDecisionLevel level,
		ControlPcTaskEvent event,
		Long missionId,
		long nowMs
	) {
		ControlPcLogThrottleKey key = throttleKey(scope, event, missionId);
		Long lastLoggedAt = lastLoggedAtByKey.get(key);
		if (lastLoggedAt != null && nowMs - lastLoggedAt < LOG_THROTTLE_MS) {
			return ControlPcLogDecision.suppressed(scope, key);
		}
		lastLoggedAtByKey.put(key, nowMs);
		return new ControlPcLogDecision(scope, level, true, false, true, key);
	}

	private ControlPcLogThrottleKey throttleKey(LogScope scope, ControlPcTaskEvent event, Long missionId) {
		return new ControlPcLogThrottleKey(
			scope,
			normalizeNullable(event.robotId()),
			normalizeNullable(event.controlRequestId()),
			missionId,
			normalizeTaskStatus(event)
		);
	}

	private boolean shouldWarnMissingMissionContext(ControlPcTaskEvent event) {
		String status = normalizeTaskStatus(event);
		return "EXECUTING".equals(status)
			|| FAILED_STATUSES.contains(status)
			|| CANCELED_STATUSES.contains(status)
			|| SAFETY_STOP_STATUSES.contains(status);
	}

	private boolean isImportantTaskEvent(ControlPcTaskEvent event) {
		String status = normalizeTaskStatus(event);
		return "COMPLETED".equals(status)
			|| FAILED_STATUSES.contains(status)
			|| CANCELED_STATUSES.contains(status)
			|| SAFETY_STOP_STATUSES.contains(status);
	}

	private boolean isRobotIdleHeartbeat(ControlPcTaskEvent event) {
		String status = normalizeTaskStatus(event);
		return ("IDLE".equals(status) || "READY".equals(status))
			&& (event.missionId() == null || event.missionId() == 0L)
			&& !StringUtils.hasText(event.controlRequestId())
			&& StringUtils.hasText(event.robotId());
	}

	private String normalizeTaskStatus(ControlPcTaskEvent event) {
		return StringUtils.hasText(event.taskStatus()) ? event.taskStatus().trim().toUpperCase() : "";
	}

	private String normalizeNullable(String value) {
		return StringUtils.hasText(value) ? value.trim() : null;
	}
}
