package com.armi.project.common.websocket.dto.payload;

import java.time.OffsetDateTime;

import com.armi.project.controlpc.dto.PointCommand;
import com.armi.project.domain.mission.entity.MissionStatus;

public record MissionCanceledEventPayload(
	String type,
	Long timestampUnixMs,
	String controlRequestId,
	Long missionId,
	Long requestId,
	Long sessionId,
	String tabletId,
	String robotId,
	MissionStatus missionStatus,
	String taskType,
	String cancelReason,
	String message,
	OffsetDateTime occurredAt,
	String taskStatus,
	String currentStep,
	Integer progressPercent,
	String errorCode,
	String result,
	String selectedLabel,
	Float selectedScore,
	PointCommand selectedPosition,
	String selectedGraspType,
	Float selectedGraspQuality,
	String selectedGraspSource,
	String planMode,
	String snapshotPath,
	Integer retryCount,
	Long executionTimeMs
) {
	public MissionCanceledEventPayload(
		Long missionId,
		Long requestId,
		Long sessionId,
		String tabletId,
		MissionStatus missionStatus,
		String cancelReason,
		String message,
		OffsetDateTime occurredAt
	) {
		this("MISSION_CANCELED", null, null, missionId, requestId, sessionId, tabletId, null, missionStatus, null, cancelReason, message,
			occurredAt, null, null, null, null, null, null, null, null, null, null, null, null, null, null, null);
	}

	public MissionCanceledEventPayload(
		Long missionId,
		Long requestId,
		Long sessionId,
		String tabletId,
		MissionStatus missionStatus,
		String cancelReason,
		String message,
		OffsetDateTime occurredAt,
		String taskStatus,
		String currentStep,
		String errorCode,
		Integer retryCount
	) {
		this("MISSION_CANCELED", null, null, missionId, requestId, sessionId, tabletId, null, missionStatus, null, cancelReason, message,
			occurredAt, taskStatus, currentStep, null, errorCode, null, null, null, null, null, null, null, null,
			null, retryCount, null);
	}
}
