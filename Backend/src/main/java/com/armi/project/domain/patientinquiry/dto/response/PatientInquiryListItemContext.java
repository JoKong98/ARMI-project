package com.armi.project.domain.patientinquiry.dto.response;

import java.time.OffsetDateTime;

import com.armi.project.domain.patient.entity.Sex;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;

public record PatientInquiryListItemContext(
	Long patientInquiryId,
	Long missionId,
	Long patientId,
	String patientName,
	Integer patientAge,
	Sex patientSex,
	Long bedStationId,
	String roomCode,
	String bedNumber,
	String content,
	String memoText,
	InquiryCategory category,
	InquiryStatus inquiryStatus,
	OffsetDateTime createdAt,
	Long resolvedBy,
	OffsetDateTime resolvedAt
) {
}
