package com.armi.project.domain.patient.converter;

import java.util.List;

import org.springframework.stereotype.Component;

import com.armi.project.domain.patient.dto.response.PatientListItemContext;
import com.armi.project.domain.patient.dto.response.PatientListResponse;
import com.armi.project.domain.patient.dto.response.PatientListResponse.PatientItemResponse;

@Component
public class PatientConverter {

	public PatientListResponse toListResponse(List<PatientListItemContext> contexts) {
		return new PatientListResponse(
			contexts.stream().map(this::toItemResponse).toList()
		);
	}

	private PatientItemResponse toItemResponse(PatientListItemContext context) {
		return new PatientItemResponse(
			context.patientId(),
			context.name(),
			context.age(),
			context.sex() != null ? context.sex().name() : null,
			context.patientStatus() != null ? context.patientStatus().name() : null,
			context.bedStationId(),
			context.roomCode(),
			context.bedNumber()
		);
	}
}
