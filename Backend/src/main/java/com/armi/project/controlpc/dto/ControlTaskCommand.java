package com.armi.project.controlpc.dto;

public record ControlTaskCommand(
	String missionId,
	ControlTaskType controlTaskType,
	String targetItem,
	String deliveryZone,
	PointCommand deliveryPosition,
	Boolean deliveryZIsSurface,
	Integer maxRetries,
	Boolean execute,
	Integer timeoutSec,
	String planMode
) {
}
