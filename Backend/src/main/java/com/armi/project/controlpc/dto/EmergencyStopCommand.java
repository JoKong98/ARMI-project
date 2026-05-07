package com.armi.project.controlpc.dto;

public record EmergencyStopCommand(
	String controlRequestId,
	Long missionId,
	Long requestId,
	Long sessionId,
	String tabletId,
	Long patientId,
	Long bedStationId,
	String robotId,
	String reason,
	Integer timeoutSec,
	Integer maxRetries
) {
}
