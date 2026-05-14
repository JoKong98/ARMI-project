package com.armi.project.common.websocket.dto.payload;

public record StaffRobotStatusEventPayload(
	String type,
	Long timestampUnixMs,
	String robotId,
	String robotStatus,
	String taskStatus,
	String displayStatus,
	Boolean online,
	String message
) {
}
