package com.armi.project.controlpc.dto;

public record EmergencyStopDispatchCommand(
	String tabletId,
	String robotId,
	Long requestId,
	Long sessionId,
	Long patientId,
	Long bedStationId,
	String reason,
	Integer timeoutMs,
	Integer maxRetry
) {
}
