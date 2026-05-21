package com.armi.project.common.websocket.dto.payload;

import java.time.OffsetDateTime;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;

public record InquiryStatusChangedEventPayload(
	Long patientInquiryId,
	Long patientId,
	Long bedStationId,
	String roomCode,
	String content,
	InquiryCategory category,
	InquiryStatus inquiryStatus,
	Long resolvedBy,
	OffsetDateTime resolvedAt,
	OffsetDateTime updatedAt
) {
}
