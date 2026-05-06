package com.armi.project.controlpc.dto;

public record ControlPcTaskEvent(
	Long missionId,
	String robotId,
	String taskStatus,
	String currentStep,
	Integer progressPercent,
	String message,
	String errorCode,
	String failReason,
	String result,
	Integer retryCount
) {
}
