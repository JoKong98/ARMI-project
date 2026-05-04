package com.armi.project.domain.patient.dto.response;

public record PatientHomeContext(
	Long patientId,
	String patientName,
	boolean voiceRegistered
) {
}
