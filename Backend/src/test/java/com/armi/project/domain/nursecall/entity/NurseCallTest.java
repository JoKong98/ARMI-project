package com.armi.project.domain.nursecall.entity;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.nursecall.exception.NurseCallErrorCode;

class NurseCallTest {

	@Test
	@DisplayName("PENDING 상태 호출은 IN_PROGRESS 상태로 변경할 수 있다")
	void changeStatus_pendingToInProgress() {
		NurseCall nurseCall = createNurseCall(NurseCallStatus.PENDING);

		nurseCall.changeStatus(NurseCallStatus.IN_PROGRESS, 1L);

		assertThat(nurseCall.getNurseCallStatus()).isEqualTo(NurseCallStatus.IN_PROGRESS);
		assertThat(nurseCall.getResolvedBy()).isNull();
		assertThat(nurseCall.getResolvedAt()).isNull();
	}

	@Test
	@DisplayName("IN_PROGRESS 상태 호출은 RESOLVED 상태로 변경하며 resolved_by와 resolved_at을 저장한다")
	void changeStatus_inProgressToResolved() {
		NurseCall nurseCall = createNurseCall(NurseCallStatus.IN_PROGRESS);

		nurseCall.changeStatus(NurseCallStatus.RESOLVED, 1L);

		assertThat(nurseCall.getNurseCallStatus()).isEqualTo(NurseCallStatus.RESOLVED);
		assertThat(nurseCall.getResolvedBy()).isEqualTo(1L);
		assertThat(nurseCall.getResolvedAt()).isNotNull();
	}

	@Test
	@DisplayName("RESOLVED 상태 호출은 더 이상 변경할 수 없다")
	void changeStatus_alreadyResolved() {
		NurseCall nurseCall = createNurseCall(NurseCallStatus.RESOLVED);

		assertThatThrownBy(() -> nurseCall.changeStatus(NurseCallStatus.CANCELED, 1L))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.ALREADY_RESOLVED));
	}

	@Test
	@DisplayName("PENDING 상태 호출은 RESOLVED 상태로 바로 변경할 수 없다")
	void changeStatus_invalidTransition() {
		NurseCall nurseCall = createNurseCall(NurseCallStatus.PENDING);

		assertThatThrownBy(() -> nurseCall.changeStatus(NurseCallStatus.RESOLVED, 1L))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.INVALID_STATUS_TRANSITION));
	}

	private NurseCall createNurseCall(NurseCallStatus status) {
		NurseCall nurseCall = NurseCall.create(5008L, 101L, NurseCallPriority.EMERGENCY);
		setField(nurseCall, "nurseCallStatus", status);
		return nurseCall;
	}
}
