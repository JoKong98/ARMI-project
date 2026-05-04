package com.armi.project.domain.patientinquiry.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListItemContext;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;
import com.armi.project.domain.patientinquiry.exception.PatientInquiryErrorCode;
import com.armi.project.domain.patientinquiry.repository.PatientInquiryRepository;

@ExtendWith(MockitoExtension.class)
class PatientInquiryServiceImplTest {

	@Mock
	private PatientInquiryRepository patientInquiryRepository;

	@InjectMocks
	private PatientInquiryServiceImpl patientInquiryService;

	@Test
	@DisplayName("Creates patient inquiry")
	void createPatientInquiry_success() {
		PatientInquiry patientInquiry = createPatientInquiry();
		setField(patientInquiry, "patientInquiryId", 3001L);

		when(patientInquiryRepository.save(org.mockito.ArgumentMatchers.any(PatientInquiry.class)))
			.thenReturn(patientInquiry);

		PatientInquiry result = patientInquiryService.createPatientInquiry(
			5102L,
			101L,
			"I have a question.",
			"I have a question.",
			InquiryCategory.PATIENT_QUESTION
		);

		assertThat(result.getPatientInquiryId()).isEqualTo(3001L);
		assertThat(result.getInquiryStatus()).isEqualTo(InquiryStatus.PENDING);
		verify(patientInquiryRepository).save(org.mockito.ArgumentMatchers.any(PatientInquiry.class));
	}

	@Test
	@DisplayName("필터 조건으로 환자 문의 목록을 조회한다")
	void getPatientInquiryList_success() {
		PageRequest pageable = PageRequest.of(0, 10);
		PatientInquiryListItemContext context = new PatientInquiryListItemContext(
			3001L,
			5102L,
			101L,
			"김수현",
			12L,
			"501",
			"A",
			"오른쪽 어깨 통증",
			InquiryCategory.SYMPTOM_REPORT,
			InquiryStatus.PENDING,
			null,
			null,
			null
		);

		when(patientInquiryRepository.findPatientInquiryList(
			InquiryStatus.PENDING,
			InquiryCategory.SYMPTOM_REPORT,
			pageable
		)).thenReturn(new PageImpl<>(List.of(context)));

		List<PatientInquiryListItemContext> result = patientInquiryService.getPatientInquiryList(
			InquiryStatus.PENDING,
			InquiryCategory.SYMPTOM_REPORT,
			pageable
		);

		assertThat(result).containsExactly(context);
	}

	@Test
	@DisplayName("환자 문의 상태를 확인됨으로 변경한다")
	void updatePatientInquiryStatus_checked_success() {
		PatientInquiry patientInquiry = createPatientInquiry();
		setField(patientInquiry, "patientInquiryId", 3001L);

		when(patientInquiryRepository.findById(3001L)).thenReturn(Optional.of(patientInquiry));

		PatientInquiry result = patientInquiryService.updatePatientInquiryStatus(3001L, InquiryStatus.CHECKED, 1L);

		assertThat(result.getInquiryStatus()).isEqualTo(InquiryStatus.CHECKED);
		assertThat(result.getResolvedBy()).isNull();
	}

	@Test
	@DisplayName("환자 문의 상태를 처리 완료로 변경하면 처리자와 처리 시각을 저장한다")
	void updatePatientInquiryStatus_resolved_success() {
		PatientInquiry patientInquiry = createPatientInquiry();
		setField(patientInquiry, "patientInquiryId", 3001L);

		when(patientInquiryRepository.findById(3001L)).thenReturn(Optional.of(patientInquiry));

		PatientInquiry result = patientInquiryService.updatePatientInquiryStatus(3001L, InquiryStatus.RESOLVED, 1L);

		assertThat(result.getInquiryStatus()).isEqualTo(InquiryStatus.RESOLVED);
		assertThat(result.getResolvedBy()).isEqualTo(1L);
		assertThat(result.getResolvedAt()).isNotNull();
	}

	@Test
	@DisplayName("존재하지 않는 문의이면 NOT_FOUND 예외가 발생한다")
	void updatePatientInquiryStatus_notFound() {
		when(patientInquiryRepository.findById(999L)).thenReturn(Optional.empty());

		assertThatThrownBy(() -> patientInquiryService.updatePatientInquiryStatus(999L, InquiryStatus.CHECKED, 1L))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(PatientInquiryErrorCode.NOT_FOUND));
	}

	@Test
	@DisplayName("이미 완료된 문의 상태를 변경하면 ALREADY_RESOLVED 예외가 발생한다")
	void updatePatientInquiryStatus_alreadyResolved() {
		PatientInquiry patientInquiry = createPatientInquiry();
		patientInquiry.changeStatus(InquiryStatus.RESOLVED, 1L);

		when(patientInquiryRepository.findById(3001L)).thenReturn(Optional.of(patientInquiry));

		assertThatThrownBy(() -> patientInquiryService.updatePatientInquiryStatus(3001L, InquiryStatus.CHECKED, 1L))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(PatientInquiryErrorCode.ALREADY_RESOLVED));
	}

	@Test
	@DisplayName("메모 길이가 1000자를 초과하면 MEMO_TOO_LONG 예외가 발생한다")
	void updatePatientInquiryMemo_tooLong() {
		PatientInquiry patientInquiry = createPatientInquiry();
		String memoText = "a".repeat(1001);

		when(patientInquiryRepository.findById(3001L)).thenReturn(Optional.of(patientInquiry));

		assertThatThrownBy(() -> patientInquiryService.updatePatientInquiryMemo(3001L, memoText))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(PatientInquiryErrorCode.MEMO_TOO_LONG));
	}

	private PatientInquiry createPatientInquiry() {
		return PatientInquiry.create(
			5102L,
			101L,
			"오른쪽 어깨 통증",
			"오른쪽 어깨 통증",
			InquiryCategory.SYMPTOM_REPORT
		);
	}
}
