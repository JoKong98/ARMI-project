package com.armi.project.domain.patientinquiry.converter;

import java.util.List;

import org.springframework.stereotype.Component;

import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListItemContext;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListResponse;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListResponse.PatientInquiryItemResponse;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryMemoUpdateResponse;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryStatusUpdateResponse;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;

@Component
public class PatientInquiryConverter {

	public PatientInquiryListResponse toListResponse(List<PatientInquiryListItemContext> contexts) {
		List<PatientInquiryItemResponse> items = contexts.stream()
			.map(this::toItemResponse)
			.toList();

		return new PatientInquiryListResponse(items);
	}

	private PatientInquiryItemResponse toItemResponse(PatientInquiryListItemContext context) {
		return new PatientInquiryItemResponse(
			context.patientInquiryId(),
			context.missionId(),
			context.patientId(),
			context.patientName(),
			context.patientAge(),
			context.patientSex() != null ? context.patientSex().name() : null,
			context.bedStationId(),
			context.roomCode(),
			context.bedNumber(),
			context.content(),
			context.memoText(),
			context.category().name(),
			context.inquiryStatus().name(),
			context.createdAt(),
			context.resolvedBy(),
			context.resolvedAt()
		);
	}

	public PatientInquiryStatusUpdateResponse toStatusUpdateResponse(PatientInquiry patientInquiry) {
		return new PatientInquiryStatusUpdateResponse(
			patientInquiry.getPatientInquiryId(),
			patientInquiry.getInquiryStatus().name(),
			patientInquiry.getResolvedBy(),
			patientInquiry.getResolvedAt()
		);
	}

	public PatientInquiryMemoUpdateResponse toMemoUpdateResponse(PatientInquiry patientInquiry) {
		return new PatientInquiryMemoUpdateResponse(
			patientInquiry.getPatientInquiryId(),
			patientInquiry.getMemoText()
		);
	}
}
