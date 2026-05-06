package com.armi.project.common.websocket.dto.payload;

public record SafetyStopEventPayload(
	Long missionId,
	String robotId,
	String taskStatus,
	String statusMessage,
	String errorCode
) {
}
