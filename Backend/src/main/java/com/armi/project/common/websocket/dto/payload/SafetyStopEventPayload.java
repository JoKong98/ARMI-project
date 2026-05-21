package com.armi.project.common.websocket.dto.payload;

import com.armi.project.controlpc.dto.PointCommand;
import com.armi.project.domain.mission.entity.MissionStatus;

public record SafetyStopEventPayload(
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
	public SafetyStopEventPayload(
		Long missionId,
		String robotId,
		String taskStatus,
		String message,
		String errorCode
	) {
		this("SAFETY_STOP", null, null, missionId, robotId, MissionStatus.CANCELED, null, taskStatus, null, null, message,
			errorCode, null, null, null, null, null, null, null, null, null, null, null);
	}
}
