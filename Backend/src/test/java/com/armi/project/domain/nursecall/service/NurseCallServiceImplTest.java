package com.armi.project.domain.nursecall.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;

import com.armi.project.domain.nursecall.dto.response.NurseCallListItemContext;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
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
		PageRequest pageable = PageRequest.of(0, 10);
		NurseCallListItemContext context = new NurseCallListItemContext(
			9001L,
			5008L,
			101L,
			"김수현",
			12L,
			"501",
			"A",
			NurseCallPriority.EMERGENCY,
			NurseCallStatus.PENDING,
			null,
			null
		);

		when(nurseCallRepository.findNurseCallList(
			NurseCallStatus.PENDING,
			NurseCallPriority.EMERGENCY,
			pageable
		)).thenReturn(new PageImpl<>(List.of(context)));

		List<NurseCallListItemContext> result = nurseCallService.getNurseCallList(
			NurseCallStatus.PENDING,
			NurseCallPriority.EMERGENCY,
			pageable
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
}
