package com.armi.project.controlpc.dto;

public record ControlTaskCommand(
	String controlRequestId,
	Long missionId,
	Long requestId,
	Long sessionId,
	String tabletId,
	Long patientId,
	Long bedStationId,
	String robotId,
	ControlTaskType controlTaskType,
	String targetItem,
	String deliveryZone,
	PointCommand deliveryPosition,
	Boolean deliveryZIsSurface,
	Integer maxRetries,
	Integer timeoutSec,
	Boolean planOnly,
	String planMode
) {
}
