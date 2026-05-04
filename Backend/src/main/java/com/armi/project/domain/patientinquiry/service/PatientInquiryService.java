package com.armi.project.domain.patientinquiry.service;

import java.util.List;

import org.springframework.data.domain.Pageable;

import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListItemContext;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;

public interface PatientInquiryService {

	/**
	 * Creates a patient inquiry.
	 *
	 * @param missionId mission ID linked to the inquiry
	 * @param patientId patient ID linked to the inquiry
	 * @param rawText original patient utterance
	 * @param content staff-facing inquiry content
	 * @param category inquiry category
	 * @return saved patient inquiry
	 */
	PatientInquiry createPatientInquiry(
		Long missionId,
		Long patientId,
		String rawText,
		String content,
		InquiryCategory category
	);

	/**
	 * 환자 문의 목록을 조회합니다.
	 *
	 * @param status 문의 상태 필터
	 * @param category 문의 분류 필터
	 * @param pageable 페이지 정보
	 * @return 환자 문의 목록
	 */
	List<PatientInquiryListItemContext> getPatientInquiryList(
		InquiryStatus status,
		InquiryCategory category,
		Pageable pageable
	);

	/**
	 * 환자 문의 상태를 변경합니다.
	 *
	 * @param patientInquiryId 상태를 변경할 문의 ID
	 * @param status 변경할 문의 상태
	 * @param staffId 처리 의료진 ID
	 * @return 변경된 환자 문의
	 */
	PatientInquiry updatePatientInquiryStatus(Long patientInquiryId, InquiryStatus status, Long staffId);

	/**
	 * 환자 문의 메모를 저장합니다.
	 *
	 * @param patientInquiryId 메모를 저장할 문의 ID
	 * @param memoText 의료진 내부 메모
	 * @return 변경된 환자 문의
	 */
	PatientInquiry updatePatientInquiryMemo(Long patientInquiryId, String memoText);
}
