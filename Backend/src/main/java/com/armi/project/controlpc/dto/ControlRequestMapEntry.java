package com.armi.project.controlpc.dto;

import java.time.OffsetDateTime;

public record ControlRequestMapEntry(
	String controlRequestId,
	Long missionId,
	Long requestId,
	Long sessionId,
	String tabletId,
	Long patientId,
	Long bedStationId,
	String robotId,
	OffsetDateTime createdAt
) {
}
