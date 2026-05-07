package com.armi.project.controlpc.dto;

public record ControlSubmitResult(
	boolean success,
	String result,
	String taskStatus,
	String errorCode,
	String message,
	String selectedLabel,
	Double selectedScore,
	PointCommand selectedPosition,
	String snapshotPath,
	Integer retryCount,
	Long executionTimeMs,
	String selectedGraspType,
	Float selectedGraspQuality,
	String selectedGraspSource,
	String planMode
) {
}
