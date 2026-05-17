package com.armi.project.controlpc.service;

import java.time.OffsetDateTime;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class ControlPcRuntimeUpdater {

	private static final Set<String> COMPLETED_STATUSES = Set.of("COMPLETED");
	private static final Set<String> FAILED_STATUSES = Set.of("FAILED", "HW_ERROR");
	private static final Set<String> CANCELED_STATUSES = Set.of("CANCELED");
	private static final Set<String> SAFETY_STOP_STATUSES = Set.of("SAFETY_STOP");
	private static final long ROBOT_RUNTIME_REFRESH_INTERVAL_SECONDS = 30L;
	private static final long MISSION_RUNTIME_PROGRESS_INTERVAL_SECONDS = 1L;
	private static final long MISSION_RUNTIME_REFRESH_INTERVAL_SECONDS = 30L;

	private final ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	NormalRuntimeUpdatePlan planNormal(
		ControlPcTaskEvent event,
		ControlPcMissionResolutionResult context,
		OffsetDateTime now
	) {
		UpdateMissionRuntimeStateCommand missionCommand = buildMissionRuntimeCommand(event, context, now);
		RuntimeWriteDecision missionDecision = shouldUpdateMissionRuntime(
			context.missionRuntime(),
			missionCommand,
			event,
			now
		)
			? RuntimeWriteDecision.write(RuntimeWriteTarget.MISSION, missionCommand)
			: RuntimeWriteDecision.skip(RuntimeWriteTarget.MISSION, normalMissionSkipReason(
				context.missionRuntime(),
				missionCommand,
				now
			));

		RuntimeWriteDecision robotDecision = planRobot(event, context.missionId(), context.robotId(), now, false);
		return new NormalRuntimeUpdatePlan(missionDecision, robotDecision);
	}

	TerminalRuntimeUpdatePlan planTerminal(
		ControlPcTaskEvent event,
		ControlPcMissionResolutionResult context,
		OffsetDateTime now
	) {
		UpdateMissionRuntimeStateCommand missionCommand = buildMissionRuntimeCommand(event, context, now);
		RuntimeWriteDecision robotDecision = ControlPcTaskEventProcessor.ROBOT_DISCONNECTED_ERROR_CODE.equals(event.errorCode())
			? RuntimeWriteDecision.write(
				RuntimeWriteTarget.ROBOT,
				new UpdateRobotRuntimeStateCommand(
					context.robotId(),
					RobotRuntimeStatus.OFFLINE,
					context.missionId(),
					RobotTaskStatus.FAILED,
					ControlPcTaskEventProcessor.ROBOT_DISCONNECTED_ERROR_CODE,
					now
				)
			)
			: planRobot(event, context.missionId(), context.robotId(), now, true);
		return new TerminalRuntimeUpdatePlan(
			RuntimeWriteDecision.write(RuntimeWriteTarget.MISSION, missionCommand),
			robotDecision,
			planTerminalTablet(context, now)
		);
	}

	private RuntimeWriteDecision planRobot(
		ControlPcTaskEvent event,
		Long missionId,
		String robotId,
		OffsetDateTime now,
		boolean terminal
	) {
		if (!StringUtils.hasText(robotId)) {
			return RuntimeWriteDecision.skip(RuntimeWriteTarget.ROBOT, RuntimeSkipReason.MISSING_CONTEXT);
		}
		RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return RuntimeWriteDecision.skip(RuntimeWriteTarget.ROBOT, RuntimeSkipReason.STORE_UNAVAILABLE);
		}
		Optional<RobotRuntimeState> currentState = store.findByRobotId(robotId);
		RobotRuntimeState current = currentState != null ? currentState.orElse(null) : null;
		UpdateRobotRuntimeStateCommand command = buildRobotRuntimeCommand(event, robotId, missionId, now);
		if (terminal || shouldUpdateRobotRuntime(current, command, event, now)) {
			return RuntimeWriteDecision.write(RuntimeWriteTarget.ROBOT, command);
		}
		return RuntimeWriteDecision.skip(RuntimeWriteTarget.ROBOT, RuntimeSkipReason.THROTTLED);
	}

	private RuntimeWriteDecision planTerminalTablet(ControlPcMissionResolutionResult context, OffsetDateTime now) {
		if (!StringUtils.hasText(context.tabletId())) {
			return RuntimeWriteDecision.skip(RuntimeWriteTarget.TABLET, RuntimeSkipReason.MISSING_CONTEXT);
		}
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return RuntimeWriteDecision.skip(RuntimeWriteTarget.TABLET, RuntimeSkipReason.STORE_UNAVAILABLE);
		}
		TabletRuntimeState current = store.findByTabletId(context.tabletId()).orElse(null);
		if (current != null && !context.missionId().equals(current.missionId())) {
			return RuntimeWriteDecision.skip(RuntimeWriteTarget.TABLET, RuntimeSkipReason.MISSING_CONTEXT);
		}
		return RuntimeWriteDecision.write(
			RuntimeWriteTarget.TABLET,
			new UpdateTabletRuntimeStateCommand(
				context.tabletId(),
				current == null ? context.patientId() : current.patientId(),
				current == null ? context.bedStationId() : current.bedStationId(),
				current == null ? null : current.robotId(),
				current == null ? context.sessionId() : current.sessionId(),
				null,
				current == null ? null : current.nurseCallId(),
				current == null || current.hasActiveSession(),
				false,
				current != null && current.hasActiveNurseCall(),
				now
			)
		);
	}

	private UpdateMissionRuntimeStateCommand buildMissionRuntimeCommand(
		ControlPcTaskEvent event,
		ControlPcMissionResolutionResult context,
		OffsetDateTime now
	) {
		MissionRuntimeState current = context.missionRuntime();
		return new UpdateMissionRuntimeStateCommand(
			context.missionId(),
			valueFrom(context.requestId(), current != null ? current.requestId() : null),
			valueFrom(context.sessionId(), current != null ? current.sessionId() : null),
			valueFrom(context.patientId(), current != null ? current.patientId() : null),
			valueFrom(context.tabletId(), current != null ? current.tabletId() : null),
			valueFrom(context.bedStationId(), current != null ? current.bedStationId() : null),
			valueFrom(context.robotId(), current != null ? current.robotId() : null),
			current != null ? current.intent() : null,
			toMissionStatus(event.taskStatus(), current != null ? current.missionStatus() : MissionStatus.IN_PROGRESS),
			current != null ? current.requestedTarget() : null,
			event.currentStep(),
			event.progressPercent(),
			null,
			current != null ? current.stepList() : null,
			toTaskStatus(event.taskStatus()),
			event.message(),
			event.errorCode(),
			event.retryCount(),
			failureReason(event),
			now
		);
	}

	private UpdateRobotRuntimeStateCommand buildRobotRuntimeCommand(
		ControlPcTaskEvent event,
		String robotId,
		Long missionId,
		OffsetDateTime now
	) {
		String taskStatus = event.taskStatus() != null ? event.taskStatus().toUpperCase() : "";
		return new UpdateRobotRuntimeStateCommand(
			robotId,
			toRobotRuntimeStatus(taskStatus),
			toCurrentMissionId(taskStatus, missionId),
			toTaskStatus(taskStatus),
			event.errorCode(),
			now
		);
	}

	private boolean shouldUpdateRobotRuntime(
		RobotRuntimeState current,
		UpdateRobotRuntimeStateCommand next,
		ControlPcTaskEvent event,
		OffsetDateTime now
	) {
		if (current == null || isFinalEvent(event) || isSafetyStopEvent(event)) {
			return true;
		}
		if (hasImportantRobotStateChange(current, next)) {
			return true;
		}
		return isDue(current.lastSeenAt(), now, ROBOT_RUNTIME_REFRESH_INTERVAL_SECONDS);
	}

	private boolean shouldUpdateMissionRuntime(
		MissionRuntimeState current,
		UpdateMissionRuntimeStateCommand next,
		ControlPcTaskEvent event,
		OffsetDateTime now
	) {
		if (current == null || isFinalEvent(event) || isSafetyStopEvent(event)) {
			return true;
		}
		if (hasImportantMissionStateChange(current, next)) {
			return true;
		}
		if (isProgressOnlyChange(current, next) || isMessageOnlyChange(current, next)) {
			return isDue(current.updatedAt(), now, MISSION_RUNTIME_PROGRESS_INTERVAL_SECONDS);
		}
		if (isSameMissionRuntime(current, next)) {
			return isDue(current.updatedAt(), now, MISSION_RUNTIME_REFRESH_INTERVAL_SECONDS);
		}
		return true;
	}

	private RuntimeSkipReason normalMissionSkipReason(
		MissionRuntimeState current,
		UpdateMissionRuntimeStateCommand next,
		OffsetDateTime now
	) {
		if (current == null) {
			return RuntimeSkipReason.WRITE_REQUIRED;
		}
		if (isProgressOnlyChange(current, next) || isMessageOnlyChange(current, next)
			|| isSameMissionRuntime(current, next)) {
			return isDue(current.updatedAt(), now, MISSION_RUNTIME_PROGRESS_INTERVAL_SECONDS)
				? RuntimeSkipReason.DUPLICATE_RUNTIME_STATE
				: RuntimeSkipReason.THROTTLED;
		}
		return RuntimeSkipReason.DUPLICATE_RUNTIME_STATE;
	}

	private boolean hasImportantRobotStateChange(RobotRuntimeState current, UpdateRobotRuntimeStateCommand next) {
		return current.robotStatus() != next.robotStatus()
			|| !Objects.equals(current.currentMissionId(), next.currentMissionId())
			|| current.lastTaskStatus() != next.lastTaskStatus()
			|| !Objects.equals(current.lastErrorCode(), next.lastErrorCode());
	}

	private boolean hasImportantMissionStateChange(MissionRuntimeState current, UpdateMissionRuntimeStateCommand next) {
		return current.missionStatus() != next.missionStatus()
			|| current.taskStatus() != next.taskStatus()
			|| !Objects.equals(current.currentStep(), next.currentStep())
			|| !Objects.equals(current.errorCode(), next.errorCode())
			|| !Objects.equals(current.failReason(), next.failReason())
			|| !Objects.equals(current.retryCount(), next.retryCount());
	}

	private boolean isProgressOnlyChange(MissionRuntimeState current, UpdateMissionRuntimeStateCommand next) {
		return isSameMissionRuntimeExcept(current, next, true, false)
			&& !Objects.equals(current.progressPercent(), next.progressPercent());
	}

	private boolean isMessageOnlyChange(MissionRuntimeState current, UpdateMissionRuntimeStateCommand next) {
		return isSameMissionRuntimeExcept(current, next, false, true)
			&& !Objects.equals(current.message(), next.message());
	}

	private boolean isSameMissionRuntime(MissionRuntimeState current, UpdateMissionRuntimeStateCommand next) {
		return isSameMissionRuntimeExcept(current, next, false, false)
			&& Objects.equals(current.progressPercent(), next.progressPercent())
			&& Objects.equals(current.message(), next.message());
	}

	private boolean isSameMissionRuntimeExcept(
		MissionRuntimeState current,
		UpdateMissionRuntimeStateCommand next,
		boolean ignoreProgress,
		boolean ignoreMessage
	) {
		return Objects.equals(current.robotId(), next.robotId())
			&& current.missionStatus() == next.missionStatus()
			&& Objects.equals(current.currentStep(), next.currentStep())
			&& (ignoreProgress || Objects.equals(current.progressPercent(), next.progressPercent()))
			&& current.taskStatus() == next.taskStatus()
			&& (ignoreMessage || Objects.equals(current.message(), next.message()))
			&& Objects.equals(current.errorCode(), next.errorCode())
			&& Objects.equals(current.failReason(), next.failReason())
			&& Objects.equals(current.retryCount(), next.retryCount());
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
		return previous == null || !previous.plusSeconds(intervalSeconds).isAfter(now);
	}

	private MissionStatus toMissionStatus(String taskStatus, MissionStatus current) {
		if (!StringUtils.hasText(taskStatus)) {
			return current;
		}
		return switch (taskStatus.toUpperCase()) {
			case "COMPLETED" -> MissionStatus.COMPLETED;
			case "FAILED", "HW_ERROR" -> MissionStatus.FAILED;
			case "CANCELED", "SAFETY_STOP" -> MissionStatus.CANCELED;
			default -> current != null ? current : MissionStatus.IN_PROGRESS;
		};
	}

	private RobotTaskStatus toTaskStatus(String taskStatus) {
		return RobotTaskStatus.from(taskStatus);
	}

	private RobotRuntimeStatus toRobotRuntimeStatus(String taskStatus) {
		if (!StringUtils.hasText(taskStatus)) {
			return RobotRuntimeStatus.UNKNOWN;
		}
		String normalizedStatus = taskStatus.toUpperCase();
		if (COMPLETED_STATUSES.contains(normalizedStatus)) {
			return RobotRuntimeStatus.IDLE;
		}
		if (CANCELED_STATUSES.contains(normalizedStatus) || SAFETY_STOP_STATUSES.contains(normalizedStatus)) {
			return RobotRuntimeStatus.STOPPED;
		}
		if (FAILED_STATUSES.contains(normalizedStatus)) {
			return RobotRuntimeStatus.ERROR;
		}
		if ("IDLE".equals(normalizedStatus) || "READY".equals(normalizedStatus)) {
			return RobotRuntimeStatus.IDLE;
		}
		return RobotRuntimeStatus.UNKNOWN;
	}

	private Long toCurrentMissionId(String taskStatus, Long missionId) {
		if (COMPLETED_STATUSES.contains(taskStatus != null ? taskStatus.toUpperCase() : "")) {
			return null;
		}
		return missionId;
	}

	private String normalizeTaskStatus(ControlPcTaskEvent event) {
		return StringUtils.hasText(event.taskStatus()) ? event.taskStatus().trim().toUpperCase() : "";
	}

	private String failureReason(ControlPcTaskEvent event) {
		return valueFrom(event.failReason(), valueFrom(event.message(), event.errorCode()));
	}

	private <T> T valueFrom(T primary, T fallback) {
		return primary != null ? primary : fallback;
	}
}
