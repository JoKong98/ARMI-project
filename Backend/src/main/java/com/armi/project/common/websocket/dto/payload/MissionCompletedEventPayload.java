package com.armi.project.common.websocket.dto.payload;

import com.armi.project.controlpc.dto.PointCommand;
import com.armi.project.domain.mission.entity.MissionStatus;

public record MissionCompletedEventPayload(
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
	public MissionCompletedEventPayload(
		Long missionId,
		String taskStatus,
		String result,
		String message
	) {
		this("MISSION_COMPLETED", null, null, missionId, null, MissionStatus.COMPLETED, null, taskStatus, null, null, message,
			null, result, null, null, null, null, null, null, null, null, null, null);
	}
}
