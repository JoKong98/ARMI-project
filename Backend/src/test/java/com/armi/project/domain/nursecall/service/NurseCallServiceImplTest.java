package com.armi.project.domain.nursecall.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.List;
import java.util.Optional;
import java.util.Set;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.nursecall.dto.response.NurseCallListItemContext;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.nursecall.exception.NurseCallErrorCode;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;

@ExtendWith(MockitoExtension.class)
class NurseCallServiceImplTest {

	@Mock
	private NurseCallRepository nurseCallRepository;

	@InjectMocks
	private NurseCallServiceImpl nurseCallService;

	@Test
	@DisplayName("필터 조건으로 간호사 호출 목록을 조회한다")
	void getNurseCallList_success() {
		NurseCallListItemContext context = new NurseCallListItemContext(
			9001L,
			5008L,
			101L,
			"김수현",
			null,
			null,
			12L,
			"501",
			"A",
			NurseCallPriority.EMERGENCY,
			NurseCallStatus.PENDING,
			"간호사 호출 요청",
			null,
			null
		);

		when(nurseCallRepository.findNurseCallList(
			NurseCallStatus.PENDING,
			NurseCallPriority.EMERGENCY,
			null
		)).thenReturn(List.of(context));

		List<NurseCallListItemContext> result = nurseCallService.getNurseCallList(
			NurseCallStatus.PENDING,
			NurseCallPriority.EMERGENCY,
			null
		);

		assertThat(result).containsExactly(context);
	}

	@Test
	@DisplayName("상태와 우선순위 기준 호출 개수를 조회한다")
	void countNurseCalls_success() {
		when(nurseCallRepository.countByStatusAndPriority(
			NurseCallStatus.PENDING,
			NurseCallPriority.EMERGENCY
		)).thenReturn(3L);

		long result = nurseCallService.countNurseCalls(NurseCallStatus.PENDING, NurseCallPriority.EMERGENCY);

		assertThat(result).isEqualTo(3L);
	}

	@Test
	@DisplayName("간호사 호출 상태를 변경한다")
	void updateNurseCallStatus_success() {
		NurseCall nurseCall = NurseCall.create(5008L, 101L, NurseCallPriority.EMERGENCY);
		setField(nurseCall, "nurseCallId", 9001L);

		when(nurseCallRepository.findById(9001L)).thenReturn(Optional.of(nurseCall));

		NurseCall result = nurseCallService.updateNurseCallStatus(9001L, NurseCallStatus.IN_PROGRESS, 1L);

		assertThat(result.getNurseCallStatus()).isEqualTo(NurseCallStatus.IN_PROGRESS);
	}

	@Test
	@DisplayName("PENDING nurse call can be resolved directly")
	void updateNurseCallStatus_pendingToResolved() {
		NurseCall nurseCall = NurseCall.create(5008L, 101L, NurseCallPriority.EMERGENCY);
		setField(nurseCall, "nurseCallId", 9001L);

		when(nurseCallRepository.findById(9001L)).thenReturn(Optional.of(nurseCall));

		NurseCall result = nurseCallService.updateNurseCallStatus(9001L, NurseCallStatus.RESOLVED, 1L);

		assertThat(result.getNurseCallStatus()).isEqualTo(NurseCallStatus.RESOLVED);
		assertThat(result.getResolvedBy()).isEqualTo(1L);
		assertThat(result.getResolvedAt()).isNotNull();
	}

	@Test
	@DisplayName("존재하지 않는 호출이면 NOT_FOUND 예외가 발생한다")
	void updateNurseCallStatus_notFound() {
		when(nurseCallRepository.findById(999L)).thenReturn(Optional.empty());

		assertThatThrownBy(() -> nurseCallService.updateNurseCallStatus(999L, NurseCallStatus.IN_PROGRESS, 1L))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.NOT_FOUND));
	}

	@Test
	@DisplayName("active emergency nurse call only matches EMERGENCY calls in active statuses")
	void hasActiveEmergencyNurseCall_usesEmergencyOnlyPolicy() {
		when(nurseCallRepository.existsByPatientIdAndPriorityAndNurseCallStatusIn(
			any(),
			any(),
			any()
		)).thenReturn(true);

		boolean result = nurseCallService.hasActiveEmergencyNurseCall(101L);

		ArgumentCaptor<Set<NurseCallStatus>> statusCaptor = ArgumentCaptor.forClass(Set.class);
		assertThat(result).isTrue();
		verify(nurseCallRepository).existsByPatientIdAndPriorityAndNurseCallStatusIn(
			eq(101L),
			eq(NurseCallPriority.EMERGENCY),
			statusCaptor.capture()
		);
		assertThat(statusCaptor.getValue()).containsExactlyInAnyOrder(
			NurseCallStatus.PENDING,
			NurseCallStatus.IN_PROGRESS
		);
	}
}
