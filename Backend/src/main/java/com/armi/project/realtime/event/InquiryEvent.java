package com.armi.project.realtime.event;

import com.armi.project.domain.patientinquiry.entity.InquiryStatus;

public record InquiryEvent(
	String eventType,
	String tabletId,
	Long patientInquiryId,
	InquiryStatus inquiryStatus,
	String message
) {
}
