package com.armi.project.controlpc.service;

import java.time.OffsetDateTime;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;

import lombok.extern.slf4j.Slf4j;

@Component
@Slf4j
public class MissionWebSocketPublishGate {

	private static final long MISSION_WEBSOCKET_PROGRESS_INTERVAL_SECONDS = 1L;
	private static final long TERMINAL_DUPLICATE_LOG_THROTTLE_SECONDS = 3L;
	private static final Set<String> COMPLETED_STATUSES = Set.of("COMPLETED");
	private static final Set<String> FAILED_STATUSES = Set.of("FAILED", "HW_ERROR");
	private static final Set<String> CANCELED_STATUSES = Set.of("CANCELED");
	private static final Set<String> SAFETY_STOP_STATUSES = Set.of("SAFETY_STOP");

	private final ConcurrentMap<Long, OffsetDateTime> lastPublishedAtByMissionId = new ConcurrentHashMap<>();
	private final ConcurrentMap<Long, MissionWebSocketPublishSnapshot> lastPublishedSnapshotByMissionId =
		new ConcurrentHashMap<>();
	private final ConcurrentMap<Long, TerminalPublishSnapshot> terminalPublishedSnapshotByMissionId =
		new ConcurrentHashMap<>();
	private final ConcurrentMap<TerminalDuplicateLogKey, OffsetDateTime> lastTerminalDuplicateLoggedAtByKey =
		new ConcurrentHashMap<>();

	public MissionPublishDecision decide(ControlPcTaskEvent event, Long missionId, OffsetDateTime now) {
		if (isSafetyStopEvent(event)) {
			TerminalPublishSnapshot terminalSnapshot = terminalPublishedSnapshotByMissionId.get(missionId);
			if (terminalSnapshot != null) {
				logTerminalDuplicate(event, missionId, now, terminalSnapshot);
				return new MissionPublishDecision(false, PublishDecisionReason.TERMINAL_DUPLICATE_SKIPPED, true, true);
			}
			return new MissionPublishDecision(true, PublishDecisionReason.SAFETY_BYPASS, true, true);
		}
		if (isFinalEvent(event)) {
			TerminalPublishSnapshot terminalSnapshot = terminalPublishedSnapshotByMissionId.get(missionId);
			if (terminalSnapshot != null) {
				logTerminalDuplicate(event, missionId, now, terminalSnapshot);
				return new MissionPublishDecision(false, PublishDecisionReason.TERMINAL_DUPLICATE_SKIPPED, true, true);
			}
			return new MissionPublishDecision(true, PublishDecisionReason.TERMINAL_BYPASS, true, true);
		}
		MissionWebSocketPublishSnapshot lastPublishedSnapshot = lastPublishedSnapshotByMissionId.get(missionId);
		if (lastPublishedSnapshot == null) {
			return new MissionPublishDecision(true, PublishDecisionReason.FIRST_EVENT, false, false);
		}
		if (hasImportantWebSocketChange(lastPublishedSnapshot, event)) {
			return new MissionPublishDecision(true, PublishDecisionReason.IMPORTANT_STATUS_CHANGED, false, false);
		}
		if (!Objects.equals(lastPublishedSnapshot.progressPercent(), event.progressPercent())) {
			if (shouldPublishByThrottle(missionId, now)) {
				return new MissionPublishDecision(
					true,
					PublishDecisionReason.PROGRESS_THROTTLE_ELAPSED,
					false,
					false
				);
			}
			return new MissionPublishDecision(false, PublishDecisionReason.THROTTLED, false, false);
		}
		return new MissionPublishDecision(false, PublishDecisionReason.DUPLICATE_SKIPPED, false, false);
	}

	public void markPublished(Long missionId, ControlPcTaskEvent event, OffsetDateTime now) {
		lastPublishedAtByMissionId.put(missionId, now);
		lastPublishedSnapshotByMissionId.put(missionId, toSnapshot(missionId, event));
		if (isFinalEvent(event)) {
			terminalPublishedSnapshotByMissionId.putIfAbsent(missionId, toTerminalSnapshot(missionId, event));
		}
	}

	public void clear(Long missionId) {
		lastPublishedAtByMissionId.remove(missionId);
		lastPublishedSnapshotByMissionId.remove(missionId);
	}

	boolean hasPublishedState(Long missionId) {
		return lastPublishedAtByMissionId.containsKey(missionId)
			|| lastPublishedSnapshotByMissionId.containsKey(missionId)
			|| terminalPublishedSnapshotByMissionId.containsKey(missionId);
	}

	boolean hasTerminalPublished(Long missionId) {
		return terminalPublishedSnapshotByMissionId.containsKey(missionId);
	}

	void putLastPublishedAt(Long missionId, OffsetDateTime publishedAt) {
		lastPublishedAtByMissionId.put(missionId, publishedAt);
	}

	void putLastPublishedSnapshot(Long missionId, ControlPcTaskEvent event) {
		lastPublishedSnapshotByMissionId.put(missionId, toSnapshot(missionId, event));
	}

	private boolean shouldPublishByThrottle(Long missionId, OffsetDateTime now) {
		OffsetDateTime lastPublishedAt = lastPublishedAtByMissionId.get(missionId);
		return isDue(lastPublishedAt, now, MISSION_WEBSOCKET_PROGRESS_INTERVAL_SECONDS);
	}

	private boolean hasImportantWebSocketChange(
		MissionWebSocketPublishSnapshot lastPublishedSnapshot,
		ControlPcTaskEvent event
	) {
		return lastPublishedSnapshot.taskStatus() != toTaskStatus(event.taskStatus())
			|| !Objects.equals(lastPublishedSnapshot.currentStep(), event.currentStep())
			|| !Objects.equals(lastPublishedSnapshot.errorCode(), event.errorCode())
			|| !Objects.equals(lastPublishedSnapshot.retryCount(), event.retryCount());
	}

	private MissionWebSocketPublishSnapshot toSnapshot(Long missionId, ControlPcTaskEvent event) {
		return new MissionWebSocketPublishSnapshot(
			missionId,
			toTaskStatus(event.taskStatus()),
			event.currentStep(),
			event.progressPercent(),
			event.errorCode(),
			event.retryCount()
		);
	}

	private TerminalPublishSnapshot toTerminalSnapshot(Long missionId, ControlPcTaskEvent event) {
		return new TerminalPublishSnapshot(
			missionId,
			normalizeTaskStatus(event),
			normalizeNullable(event.errorCode()),
			normalizeNullable(event.controlRequestId())
		);
	}

	private void logTerminalDuplicate(
		ControlPcTaskEvent event,
		Long missionId,
		OffsetDateTime now,
		TerminalPublishSnapshot publishedSnapshot
	) {
		TerminalPublishSnapshot incomingSnapshot = toTerminalSnapshot(missionId, event);
		boolean sameSignature = publishedSnapshot.hasSameSignature(incomingSnapshot);
		TerminalDuplicateLogKey key = new TerminalDuplicateLogKey(
			missionId,
			incomingSnapshot.taskStatus(),
			incomingSnapshot.errorCode(),
			incomingSnapshot.controlRequestId()
		);
		OffsetDateTime previous = lastTerminalDuplicateLoggedAtByKey.putIfAbsent(key, now);
		if (previous == null) {
			if (sameSignature) {
				log.info(
					"TERMINAL_DUPLICATE_SKIPPED. missionId={}, taskStatus={}, errorCode={}, controlRequestId={}",
					missionId,
					event.taskStatus(),
					event.errorCode(),
					event.controlRequestId()
				);
				return;
			}
			log.warn(
				"TERMINAL_DUPLICATE_SIGNATURE_CHANGED. missionId={}, publishedTaskStatus={}, incomingTaskStatus={}, publishedErrorCode={}, incomingErrorCode={}, controlRequestId={}",
				missionId,
				publishedSnapshot.taskStatus(),
				event.taskStatus(),
				publishedSnapshot.errorCode(),
				event.errorCode(),
				event.controlRequestId()
			);
			return;
		}
		if (isDue(previous, now, TERMINAL_DUPLICATE_LOG_THROTTLE_SECONDS)) {
			lastTerminalDuplicateLoggedAtByKey.put(key, now);
			log.debug(
				"TERMINAL_DUPLICATE_THROTTLED. missionId={}, taskStatus={}, errorCode={}, controlRequestId={}",
				missionId,
				event.taskStatus(),
				event.errorCode(),
				event.controlRequestId()
			);
		}
	}

	private boolean isFinalEvent(ControlPcTaskEvent event) {
		String status = normalizeTaskStatus(event);
		return COMPLETED_STATUSES.contains(status)
			|| FAILED_STATUSES.contains(status)
			|| CANCELED_STATUSES.contains(status)
			|| SAFETY_STOP_STATUSES.contains(status);
	}

	private boolean isSafetyStopEvent(ControlPcTaskEvent event) {
		return SAFETY_STOP_STATUSES.contains(normalizeTaskStatus(event));
	}

	private boolean isDue(OffsetDateTime previous, OffsetDateTime now, long intervalSeconds) {
		return previous == null || previous.plusSeconds(intervalSeconds).isBefore(now)
			|| previous.plusSeconds(intervalSeconds).isEqual(now);
	}

	private RobotTaskStatus toTaskStatus(String taskStatus) {
		return RobotTaskStatus.from(taskStatus);
	}

	private String normalizeTaskStatus(ControlPcTaskEvent event) {
		return StringUtils.hasText(event.taskStatus()) ? event.taskStatus().trim().toUpperCase() : "";
	}

	private String normalizeNullable(String value) {
		return StringUtils.hasText(value) ? value.trim() : null;
	}

	private record TerminalPublishSnapshot(
		Long missionId,
		String taskStatus,
		String errorCode,
		String controlRequestId
	) {

		private boolean hasSameSignature(TerminalPublishSnapshot other) {
			return Objects.equals(missionId, other.missionId)
				&& Objects.equals(taskStatus, other.taskStatus)
				&& Objects.equals(errorCode, other.errorCode)
				&& Objects.equals(controlRequestId, other.controlRequestId);
		}
	}

	private record TerminalDuplicateLogKey(
		Long missionId,
		String taskStatus,
		String errorCode,
		String controlRequestId
	) {
	}
}
