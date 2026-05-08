package com.armi.project.domain.patient.facade;

import java.util.List;

import org.springframework.stereotype.Component;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.patient.converter.PatientConverter;
import com.armi.project.domain.patient.dto.response.PatientListItemContext;
import com.armi.project.domain.patient.dto.response.PatientListResponse;
import com.armi.project.domain.patient.service.PatientService;
import com.armi.project.domain.staff.exception.StaffErrorCode;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class StaffPatientFacade {

	private final PatientService patientService;
	private final PatientConverter patientConverter;

	public PatientListResponse getPatientList(String name, JwtAuthenticationPrincipal principal) {
		validateStaffAccess(principal);
		List<PatientListItemContext> contexts = patientService.getPatientList(name);
		return patientConverter.toListResponse(contexts);
	}

	private void validateStaffAccess(JwtAuthenticationPrincipal principal) {
		if (principal == null || principal.tokenType() != TokenType.STAFF || principal.staffId() == null) {
			throw new BusinessException(StaffErrorCode.STAFF_ACCESS_DENIED);
		}
	}
}
