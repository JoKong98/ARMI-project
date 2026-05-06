package com.armi.project.domain.nursecall.facade;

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
import com.armi.project.domain.nursecall.converter.NurseCallConverter;
import com.armi.project.domain.nursecall.dto.request.NurseCallStatusUpdateRequest;
import com.armi.project.domain.nursecall.dto.response.NurseCallListItemContext;
import com.armi.project.domain.nursecall.dto.response.NurseCallListResponse;
import com.armi.project.domain.nursecall.dto.response.NurseCallStatusUpdateResponse;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.nursecall.exception.NurseCallErrorCode;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.staff.exception.StaffErrorCode;

@ExtendWith(MockitoExtension.class)
class StaffNurseCallFacadeTest {

	@Mock
	private NurseCallService nurseCallService;

	@Test
	@DisplayName("의료진 호출 목록을 필터링해 조회한다")
	void getNurseCallList_success() {
		StaffNurseCallFacade facade = createFacade();
		NurseCallListItemContext context = createContext();
		PageRequest pageable = PageRequest.of(0, 10);

		when(nurseCallService.getNurseCallList(
			NurseCallStatus.PENDING,
			NurseCallPriority.EMERGENCY,
			pageable
		)).thenReturn(List.of(context));
		when(nurseCallService.countNurseCalls(null, NurseCallPriority.EMERGENCY)).thenReturn(15L);
		when(nurseCallService.countNurseCalls(NurseCallStatus.PENDING, NurseCallPriority.EMERGENCY)).thenReturn(3L);
		when(nurseCallService.countNurseCalls(NurseCallStatus.IN_PROGRESS, NurseCallPriority.EMERGENCY)).thenReturn(2L);
		when(nurseCallService.countNurseCalls(NurseCallStatus.RESOLVED, NurseCallPriority.EMERGENCY)).thenReturn(10L);

		NurseCallListResponse response = facade.getNurseCallList(
			"PENDING",
			"EMERGENCY",
			0,
			10,
			createStaffPrincipal()
		);

		assertThat(response.summary().all()).isEqualTo(15L);
		assertThat(response.summary().pending()).isEqualTo(3L);
		assertThat(response.items()).hasSize(1);
		assertThat(response.items().get(0).patientName()).isEqualTo("김수현");
		assertThat(response.items().get(0).priority()).isEqualTo("EMERGENCY");
	}

	@Test
	@DisplayName("STAFF 토큰이 아니면 STAFF_ACCESS_DENIED 예외가 발생한다")
	void getNurseCallList_accessDenied() {
		StaffNurseCallFacade facade = createFacade();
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

		assertThatThrownBy(() -> facade.getNurseCallList(null, null, null, null, principal))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(StaffErrorCode.STAFF_ACCESS_DENIED));
	}

	@Test
	@DisplayName("올바르지 않은 status 필터이면 INVALID_STATUS 예외가 발생한다")
	void getNurseCallList_invalidStatus() {
		StaffNurseCallFacade facade = createFacade();

		assertThatThrownBy(() -> facade.getNurseCallList("DONE", null, null, null, createStaffPrincipal()))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.INVALID_STATUS));
	}

	@Test
	@DisplayName("올바르지 않은 priority 필터이면 INVALID_PRIORITY 예외가 발생한다")
	void getNurseCallList_invalidPriority() {
		StaffNurseCallFacade facade = createFacade();

		assertThatThrownBy(() -> facade.getNurseCallList(null, "URGENT", null, null, createStaffPrincipal()))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.INVALID_PRIORITY));
	}

	@Test
	@DisplayName("의료진이 간호사 호출 상태를 변경한다")
	void updateNurseCallStatus_success() {
		StaffNurseCallFacade facade = createFacade();
		NurseCall nurseCall = NurseCall.create(5008L, 101L, NurseCallPriority.EMERGENCY);
		org.springframework.test.util.ReflectionTestUtils.setField(nurseCall, "nurseCallId", 9001L);
		nurseCall.changeStatus(NurseCallStatus.IN_PROGRESS, 1L);

		when(nurseCallService.updateNurseCallStatus(9001L, NurseCallStatus.IN_PROGRESS, 1L)).thenReturn(nurseCall);

		NurseCallStatusUpdateResponse response = facade.updateNurseCallStatus(
			9001L,
			new NurseCallStatusUpdateRequest("IN_PROGRESS"),
			createStaffPrincipal()
		);

		assertThat(response.nurseCallId()).isEqualTo(9001L);
		assertThat(response.nurseCallStatus()).isEqualTo("IN_PROGRESS");
		assertThat(response.resolvedBy()).isNull();
	}

	@Test
	@DisplayName("올바르지 않은 변경 상태이면 INVALID_STATUS 예외가 발생한다")
	void updateNurseCallStatus_invalidStatus() {
		StaffNurseCallFacade facade = createFacade();

		assertThatThrownBy(() -> facade.updateNurseCallStatus(
			9001L,
			new NurseCallStatusUpdateRequest("DONE"),
			createStaffPrincipal()
		))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.INVALID_STATUS));
	}

	private StaffNurseCallFacade createFacade() {
		return new StaffNurseCallFacade(nurseCallService, new NurseCallConverter());
	}

	private NurseCallListItemContext createContext() {
		return new NurseCallListItemContext(
			9001L,
			5008L,
			101L,
			"김수현",
			12L,
			"501",
			"A",
			NurseCallPriority.EMERGENCY,
			NurseCallStatus.PENDING,
			OffsetDateTime.parse("2026-04-27T10:30:00+09:00"),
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
