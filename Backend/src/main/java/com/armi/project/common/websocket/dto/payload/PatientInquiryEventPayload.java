package com.armi.project.common.websocket.dto.payload;

import com.armi.project.domain.patientinquiry.entity.InquiryStatus;

public record PatientInquiryEventPayload(
	Long patientInquiryId,
	String tabletId,
	Long patientId,
	InquiryStatus inquiryStatus,
	String message
) {
}
