package com.armi.project.domain.tablet.dto.response;

import java.time.OffsetDateTime;

public record EmergencyStopResponse(
	Long missionId,
	String robotId,
	String missionStatus,
	String taskStatus,
	String errorCode,
	String failReason,
	OffsetDateTime stoppedAt
) {
}
