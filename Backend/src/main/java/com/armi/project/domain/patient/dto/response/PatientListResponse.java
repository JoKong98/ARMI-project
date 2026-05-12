package com.armi.project.domain.patient.dto.response;

import java.util.List;

public record PatientListResponse(
	List<PatientItemResponse> items
) {

	public record PatientItemResponse(
		Long patientId,
		String name,
		Integer age,
		String sex,
		String patientStatus,
		Long bedStationId,
		String roomCode,
		String bedNumber
	) {
	}
}
