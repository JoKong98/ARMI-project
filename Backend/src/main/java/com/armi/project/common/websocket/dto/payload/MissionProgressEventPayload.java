package com.armi.project.common.websocket.dto.payload;

public record MissionProgressEventPayload(
	Long missionId,
	String taskStatus,
	String currentStep,
	Integer progressPercent,
	String statusMessage,
	Integer retryCount
) {
}
