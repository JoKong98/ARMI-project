package com.armi.project.domain.patientinquiry.dto.response;

public record PatientInquiryMemoUpdateResponse(
	Long patientInquiryId,
	String memoText
) {
}
