package com.armi.project.domain.tablet.dto.response;

public record TabletSetupResponse(
	String tabletId,
	Long patientId,
	Long bedStationId,
	String robotId,
	String accessToken,
	String tokenType,
	long expiresIn
) {
}
