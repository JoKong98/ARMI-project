package com.armi.project.domain.patientinquiry.dto.response;

import java.time.OffsetDateTime;
import java.util.List;

public record PatientInquiryListResponse(
	List<PatientInquiryItemResponse> items
) {

	public record PatientInquiryItemResponse(
		Long patientInquiryId,
		Long missionId,
		Long patientId,
		String patientName,
		Integer patientAge,
		String patientSex,
		Long bedStationId,
		String roomCode,
		String bedNumber,
		String content,
		String memoText,
		String category,
		String inquiryStatus,
		OffsetDateTime createdAt,
		Long resolvedBy,
		OffsetDateTime resolvedAt
	) {
	}
}
