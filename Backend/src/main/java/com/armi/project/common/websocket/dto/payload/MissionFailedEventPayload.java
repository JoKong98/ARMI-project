package com.armi.project.common.websocket.dto.payload;

public record MissionFailedEventPayload(
	Long missionId,
	String taskStatus,
	String errorCode,
	String failReason,
	String statusMessage,
	Integer retryCount
) {
}
