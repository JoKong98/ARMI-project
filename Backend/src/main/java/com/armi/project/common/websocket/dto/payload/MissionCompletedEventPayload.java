package com.armi.project.common.websocket.dto.payload;

public record MissionCompletedEventPayload(
	Long missionId,
	String taskStatus,
	String result,
	String statusMessage
) {
}
