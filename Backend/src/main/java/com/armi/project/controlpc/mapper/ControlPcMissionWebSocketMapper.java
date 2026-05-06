package com.armi.project.controlpc.mapper;

import java.util.Set;

import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.common.websocket.dto.payload.MissionCompletedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionFailedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionProgressEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;

@Component
public class ControlPcMissionWebSocketMapper {

	private static final String COMPLETED = "COMPLETED";
	private static final String SAFETY_STOP = "SAFETY_STOP";
	private static final Set<String> FAILED_STATUSES = Set.of("FAILED", "CANCELED", "HW_ERROR");

	public MappedMissionWebSocketEvent toMissionWebSocketEvent(ControlPcTaskEvent event) {
		if (isSafetyStop(event)) {
			return new MappedMissionWebSocketEvent(WebSocketEventType.SAFETY_STOP, toSafetyStopPayload(event));
		}
		if (isCompleted(event)) {
			return new MappedMissionWebSocketEvent(WebSocketEventType.MISSION_COMPLETED, toCompletedPayload(event));
		}
		if (isFailed(event)) {
			return new MappedMissionWebSocketEvent(WebSocketEventType.MISSION_FAILED, toFailedPayload(event));
		}
		return new MappedMissionWebSocketEvent(WebSocketEventType.MISSION_PROGRESS, toProgressPayload(event));
	}

	public MissionProgressEventPayload toProgressPayload(ControlPcTaskEvent event) {
		return new MissionProgressEventPayload(
			event.missionId(),
			event.taskStatus(),
			event.currentStep(),
			event.progressPercent(),
			event.message(),
			event.retryCount()
		);
	}

	public MissionCompletedEventPayload toCompletedPayload(ControlPcTaskEvent event) {
		return new MissionCompletedEventPayload(
			event.missionId(),
			event.taskStatus(),
			event.result(),
			event.message()
		);
	}

	public MissionFailedEventPayload toFailedPayload(ControlPcTaskEvent event) {
		return new MissionFailedEventPayload(
			event.missionId(),
			event.taskStatus(),
			event.errorCode(),
			event.failReason(),
			event.message(),
			event.retryCount()
		);
	}

	public SafetyStopEventPayload toSafetyStopPayload(ControlPcTaskEvent event) {
		return new SafetyStopEventPayload(
			event.missionId(),
			event.robotId(),
			event.taskStatus(),
			event.message(),
			event.errorCode()
		);
	}

	private boolean isCompleted(ControlPcTaskEvent event) {
		return COMPLETED.equals(normalizeTaskStatus(event));
	}

	private boolean isFailed(ControlPcTaskEvent event) {
		return FAILED_STATUSES.contains(normalizeTaskStatus(event));
	}

	private boolean isSafetyStop(ControlPcTaskEvent event) {
		return SAFETY_STOP.equals(normalizeTaskStatus(event));
	}

	private String normalizeTaskStatus(ControlPcTaskEvent event) {
		if (event == null || !StringUtils.hasText(event.taskStatus())) {
			return null;
		}
		return event.taskStatus().trim().toUpperCase();
	}
}
