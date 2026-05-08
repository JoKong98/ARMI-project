package com.armi.project.realtime.event;

import java.time.OffsetDateTime;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;

public record InquiryEvent(
	String eventType,
	String tabletId,
	Long patientInquiryId,
	Long patientId,
	Long bedStationId,
	String roomCode,
	String content,
	InquiryCategory category,
	InquiryStatus inquiryStatus,
	Long resolvedBy,
	OffsetDateTime resolvedAt,
	OffsetDateTime createdAt,
	OffsetDateTime updatedAt,
	String message
) {
}
