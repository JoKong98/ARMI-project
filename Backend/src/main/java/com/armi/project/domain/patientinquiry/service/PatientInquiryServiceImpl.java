package com.armi.project.domain.patientinquiry.service;

import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListItemContext;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;
import com.armi.project.domain.patientinquiry.exception.PatientInquiryErrorCode;
import com.armi.project.domain.patientinquiry.repository.PatientInquiryRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class PatientInquiryServiceImpl implements PatientInquiryService {

	private static final int MAX_MEMO_LENGTH = 1000;

	private final PatientInquiryRepository patientInquiryRepository;

	@Override
	@Transactional
	public PatientInquiry createPatientInquiry(
		Long missionId,
		Long patientId,
		String rawText,
		String content,
		InquiryCategory category
	) {
		PatientInquiry patientInquiry = PatientInquiry.create(missionId, patientId, rawText, content, category);
		return patientInquiryRepository.save(patientInquiry);
	}

	@Override
	@Transactional(readOnly = true)
	public List<PatientInquiryListItemContext> getPatientInquiryList(
		InquiryStatus status,
		InquiryCategory category,
		Pageable pageable
	) {
		return patientInquiryRepository.findPatientInquiryList(status, category, pageable).getContent();
	}

	@Override
	@Transactional
	public PatientInquiry updatePatientInquiryStatus(Long patientInquiryId, InquiryStatus status, Long staffId) {
		PatientInquiry patientInquiry = getPatientInquiry(patientInquiryId);
		patientInquiry.changeStatus(status, staffId);
		return patientInquiry;
	}

	@Override
	@Transactional
	public PatientInquiry updatePatientInquiryMemo(Long patientInquiryId, String memoText) {
		PatientInquiry patientInquiry = getPatientInquiry(patientInquiryId);
		validateMemo(memoText);
		patientInquiry.updateMemo(memoText);
		return patientInquiry;
	}

	private PatientInquiry getPatientInquiry(Long patientInquiryId) {
		return patientInquiryRepository.findById(patientInquiryId)
			.orElseThrow(() -> new BusinessException(PatientInquiryErrorCode.NOT_FOUND));
	}

	private void validateMemo(String memoText) {
		if (memoText != null && memoText.length() > MAX_MEMO_LENGTH) {
			throw new BusinessException(PatientInquiryErrorCode.MEMO_TOO_LONG);
		}
	}
}
