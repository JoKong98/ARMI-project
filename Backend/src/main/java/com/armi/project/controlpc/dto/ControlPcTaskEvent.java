package com.armi.project.controlpc.dto;

public record ControlPcTaskEvent(
	Long missionId,
	String robotId,
	String taskType,
	String taskStatus,
	String currentStep,
	Integer progressPercent,
	String message,
	String errorCode,
	String failReason,
	String result,
	Integer retryCount,
	Long timestampUnixMs,
	String selectedLabel,
	Double selectedScore,
	PointCommand selectedPosition,
	String snapshotPath,
	String controlRequestId,
	String selectedGraspType,
	Float selectedGraspQuality,
	String selectedGraspSource,
	String planMode,
	Integer etaSeconds,
	Long executionTimeMs,
	Long sequenceNo,
	String eventType
) {
}
