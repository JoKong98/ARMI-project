package com.armi.project.domain.patientinquiry.dto.response;

import java.time.OffsetDateTime;

import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;

public record PatientInquiryListItemContext(
	Long patientInquiryId,
	Long missionId,
	Long patientId,
	String patientName,
	Long bedStationId,
	String roomCode,
	String bedNumber,
	String content,
	InquiryCategory category,
	InquiryStatus inquiryStatus,
	OffsetDateTime createdAt,
	Long resolvedBy,
	OffsetDateTime resolvedAt
) {
}
