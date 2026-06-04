package com.armi.project.domain.patientinquiry.dto.response;

import java.time.OffsetDateTime;

public record PatientInquiryStatusUpdateResponse(
	Long patientInquiryId,
	String inquiryStatus,
	Long resolvedBy,
	OffsetDateTime resolvedAt
) {
}
