package com.armi.project.common.websocket.dto.payload;

import com.armi.project.controlpc.dto.PointCommand;
import com.armi.project.domain.mission.entity.MissionStatus;

public record MissionProgressEventPayload(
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
	public MissionProgressEventPayload(
		Long missionId,
		String taskStatus,
		String currentStep,
		Integer progressPercent,
		String message,
		Integer retryCount
	) {
		this("MISSION_PROGRESS", null, null, missionId, null, MissionStatus.IN_PROGRESS, null, taskStatus, currentStep, progressPercent,
			message, null, null, null, null, null, null, null, null, null, null, retryCount, null);
	}
}
