package com.armi.project.domain.patientinquiry.dto.request;

import jakarta.validation.constraints.NotBlank;

public record PatientInquiryStatusUpdateRequest(
	@NotBlank String inquiryStatus
) {
}
