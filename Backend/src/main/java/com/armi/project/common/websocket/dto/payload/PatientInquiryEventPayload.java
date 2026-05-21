package com.armi.project.common.websocket.dto.payload;

import com.armi.project.domain.patientinquiry.entity.InquiryStatus;

public record PatientInquiryEventPayload(
	Long patientInquiryId,
	InquiryStatus inquiryStatus,
	String message
) {
}
