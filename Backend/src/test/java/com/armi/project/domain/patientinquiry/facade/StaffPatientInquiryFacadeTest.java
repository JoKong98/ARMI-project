package com.armi.project.domain.patientinquiry.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;

import java.time.OffsetDateTime;
import java.util.List;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.domain.PageRequest;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.patientinquiry.converter.PatientInquiryConverter;
import com.armi.project.domain.patientinquiry.dto.request.PatientInquiryMemoUpdateRequest;
import com.armi.project.domain.patientinquiry.dto.request.PatientInquiryStatusUpdateRequest;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListItemContext;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListResponse;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryMemoUpdateResponse;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryStatusUpdateResponse;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;
import com.armi.project.domain.patientinquiry.exception.PatientInquiryErrorCode;
import com.armi.project.domain.patientinquiry.service.PatientInquiryService;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.realtime.publisher.RealtimePublisher;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.staff.exception.StaffErrorCode;

@ExtendWith(MockitoExtension.class)
class StaffPatientInquiryFacadeTest {

	@Mock
	private PatientInquiryService patientInquiryService;

	@Mock
	private MissionService missionService;

	@Mock
	private SessionService sessionService;

	@Mock
	private BedStationService bedStationService;

	@Mock
	private RealtimePublisher realtimePublisher;

	@Test
	@DisplayName("의료진 문의 목록을 필터링해 조회한다")
	void getPatientInquiryList_success() {
		StaffPatientInquiryFacade facade = createFacade();
		PatientInquiryListItemContext context = createContext();
		PageRequest pageable = PageRequest.of(0, 10);

		when(patientInquiryService.getPatientInquiryList(
			InquiryStatus.PENDING,
			InquiryCategory.SYMPTOM_REPORT,
			pageable
		)).thenReturn(List.of(context));

		PatientInquiryListResponse response = facade.getPatientInquiryList(
			"PENDING",
			"SYMPTOM_REPORT",
			0,
			10,
			createStaffPrincipal()
		);

		assertThat(response.items()).hasSize(1);
		assertThat(response.items().get(0).patientName()).isEqualTo("김수현");
		assertThat(response.items().get(0).category()).isEqualTo("SYMPTOM_REPORT");
		assertThat(response.items().get(0).inquiryStatus()).isEqualTo("PENDING");
	}

	@Test
	@DisplayName("STAFF 토큰이 아니면 STAFF_ACCESS_DENIED 예외가 발생한다")
	void getPatientInquiryList_accessDenied() {
		StaffPatientInquiryFacade facade = createFacade();
		JwtAuthenticationPrincipal principal = new JwtAuthenticationPrincipal(
			"TAB-05",
			TokenType.TABLET,
			"TAB-05",
			101L,
			12L,
			null,
			null,
			null,
			null
		);

		assertThatThrownBy(() -> facade.getPatientInquiryList(null, null, null, null, principal))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(StaffErrorCode.STAFF_ACCESS_DENIED));
	}

	@Test
	@DisplayName("올바르지 않은 status 필터이면 INVALID_STATUS 예외가 발생한다")
	void getPatientInquiryList_invalidStatus() {
		StaffPatientInquiryFacade facade = createFacade();

		assertThatThrownBy(() -> facade.getPatientInquiryList("DONE", null, null, null, createStaffPrincipal()))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(PatientInquiryErrorCode.INVALID_STATUS));
	}

	@Test
	@DisplayName("올바르지 않은 category 필터이면 INVALID_CATEGORY 예외가 발생한다")
	void getPatientInquiryList_invalidCategory() {
		StaffPatientInquiryFacade facade = createFacade();

		assertThatThrownBy(() -> facade.getPatientInquiryList(null, "PAIN", null, null, createStaffPrincipal()))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(PatientInquiryErrorCode.INVALID_CATEGORY));
	}

	@Test
	@DisplayName("의료진이 문의 상태를 변경한다")
	void updatePatientInquiryStatus_success() {
		StaffPatientInquiryFacade facade = createFacade();
		PatientInquiry patientInquiry = PatientInquiry.create(
			5102L,
			101L,
			"오른쪽 어깨 통증",
			"오른쪽 어깨 통증",
			InquiryCategory.SYMPTOM_REPORT
		);
		org.springframework.test.util.ReflectionTestUtils.setField(patientInquiry, "patientInquiryId", 3001L);
		patientInquiry.changeStatus(InquiryStatus.CHECKED, 1L);

		when(patientInquiryService.updatePatientInquiryStatus(3001L, InquiryStatus.CHECKED, 1L))
			.thenReturn(patientInquiry);

		PatientInquiryStatusUpdateResponse response = facade.updatePatientInquiryStatus(
			3001L,
			new PatientInquiryStatusUpdateRequest("CHECKED"),
			createStaffPrincipal()
		);

		assertThat(response.patientInquiryId()).isEqualTo(3001L);
		assertThat(response.inquiryStatus()).isEqualTo("CHECKED");
		assertThat(response.resolvedBy()).isNull();
	}

	@Test
	@DisplayName("의료진이 문의 메모를 저장한다")
	void updatePatientInquiryMemo_success() {
		StaffPatientInquiryFacade facade = createFacade();
		PatientInquiry patientInquiry = PatientInquiry.create(
			5102L,
			101L,
			"오른쪽 어깨 통증",
			"오른쪽 어깨 통증",
			InquiryCategory.SYMPTOM_REPORT
		);
		org.springframework.test.util.ReflectionTestUtils.setField(patientInquiry, "patientInquiryId", 3001L);
		patientInquiry.updateMemo("회진 시 확인 필요");

		when(patientInquiryService.updatePatientInquiryMemo(3001L, "회진 시 확인 필요")).thenReturn(patientInquiry);

		PatientInquiryMemoUpdateResponse response = facade.updatePatientInquiryMemo(
			3001L,
			new PatientInquiryMemoUpdateRequest("회진 시 확인 필요"),
			createStaffPrincipal()
		);

		assertThat(response.patientInquiryId()).isEqualTo(3001L);
		assertThat(response.memoText()).isEqualTo("회진 시 확인 필요");
	}

	private StaffPatientInquiryFacade createFacade() {
		return new StaffPatientInquiryFacade(
			patientInquiryService, 
			new PatientInquiryConverter(),
			missionService,
			sessionService,
			bedStationService,
			realtimePublisher
		);
	}

	private PatientInquiryListItemContext createContext() {
		return new PatientInquiryListItemContext(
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
			OffsetDateTime.parse("2026-04-27T10:20:00+09:00"),
			null,
			null
		);
	}

	private JwtAuthenticationPrincipal createStaffPrincipal() {
		return new JwtAuthenticationPrincipal(
			"staff01",
			TokenType.STAFF,
			null,
			null,
			null,
			1L,
			"staff01",
			"NURSE",
			null
		);
	}
}
