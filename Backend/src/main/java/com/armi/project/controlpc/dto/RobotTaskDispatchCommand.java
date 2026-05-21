package com.armi.project.controlpc.dto;

import com.armi.project.domain.mission.entity.Intent;

public record RobotTaskDispatchCommand(
	Long missionId,
	String robotId,
	Long requestId,
	Long sessionId,
	Long patientId,
	String tabletId,
	Long bedStationId,
	Intent intent,
	String targetObject,
	String deliveryZone,
	Integer timeoutMs,
	Integer maxRetry
) {
}
