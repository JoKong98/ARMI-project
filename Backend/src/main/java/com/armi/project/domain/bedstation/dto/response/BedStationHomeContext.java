package com.armi.project.domain.bedstation.dto.response;

public record BedStationHomeContext(
	Long bedStationId,
	String roomCode,
	String bedNumber,
	Long patientId,
	String robotId
) {
}
