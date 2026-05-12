package com.armi.project.domain.bedstation.dto.response;

public record BedStationSetupContext(
	Long bedStationId,
	Long patientId,
	String robotId
) {
}
