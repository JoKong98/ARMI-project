package com.armi.project.domain.patient.dto.response;

import com.armi.project.domain.patient.entity.PatientStatus;
import com.armi.project.domain.patient.entity.Sex;

public record PatientListItemContext(
	Long patientId,
	String name,
	Integer age,
	Sex sex,
	PatientStatus patientStatus,
	Long bedStationId,
	String roomCode,
	String bedNumber
) {
}
