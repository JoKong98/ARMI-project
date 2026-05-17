package com.armi.project.common.websocket.dto.payload;

import com.armi.project.controlpc.dto.PointCommand;
import com.armi.project.domain.mission.entity.MissionStatus;

public record MissionFailedEventPayload(
	String type,
	Long timestampUnixMs,
	String controlRequestId,
	Long missionId,
	String robotId,
	MissionStatus missionStatus,
	String taskType,
	String taskStatus,
	String currentStep,
	Integer progressPercent,
	String message,
	String errorCode,
	String failReason,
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
	public MissionFailedEventPayload(
		Long missionId,
		String taskStatus,
		String errorCode,
		String failReason,
		String message,
		Integer retryCount
	) {
		this("MISSION_FAILED", null, null, missionId, null, MissionStatus.FAILED, null, taskStatus, null, null, message,
			errorCode, failReason, null, null, null, null, null, null, null, null, null, retryCount, null);
	}
}
