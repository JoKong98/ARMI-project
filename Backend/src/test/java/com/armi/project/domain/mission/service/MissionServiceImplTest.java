package com.armi.project.domain.mission.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.Optional;
import java.util.Set;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.exception.MissionErrorCode;
import com.armi.project.domain.mission.repository.MissionRepository;

@ExtendWith(MockitoExtension.class)
class MissionServiceImplTest {

	@Mock
	private MissionRepository missionRepository;

	@InjectMocks
	private MissionServiceImpl missionService;

	@Test
	@DisplayName("Creates mission with RECEIVED status")
	void createMission_success() {
		Mission mission = createMission(1L);

		when(missionRepository.save(any(Mission.class))).thenReturn(mission);

		Mission result = missionService.createMission(
			7001L,
			3001L,
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			InputType.VOICE
		);

		assertThat(result.getMissionId()).isEqualTo(1L);
	}

	@Test
	@DisplayName("Creates Agent Plan mission as UNKNOWN")
	void createAgentPlanMission_success() {
		Mission mission = createAgentPlanMission(1L);

		when(missionRepository.save(any(Mission.class))).thenReturn(mission);

		Mission result = missionService.createAgentPlanMission(7001L, 3001L, InputType.VOICE);

		assertThat(result.getMissionId()).isEqualTo(1L);
		assertThat(result.getTaskType()).isEqualTo(TaskType.UNKNOWN);
		assertThat(result.getIntent()).isEqualTo(Intent.UNKNOWN);
		assertThat(result.getInputType()).isEqualTo(InputType.VOICE);
		assertThat(result.getMissionStatus()).isEqualTo(MissionStatus.RECEIVED);
	}

	@Test
	@DisplayName("Changes mission status to AI_PROCESSING")
	void changeStatus_toAiProcessing_success() {
		Mission mission = createAgentPlanMission(1L);

		when(missionRepository.save(mission)).thenReturn(mission);

		Mission result = missionService.changeStatus(mission, MissionStatus.AI_PROCESSING);

		assertThat(result.getMissionStatus()).isEqualTo(MissionStatus.AI_PROCESSING);
	}

	@Test
	@DisplayName("Fails Agent mission from AI_PROCESSING")
	void failMission_fromAiProcessing_success() {
		Mission mission = createAgentPlanMission(1L);
		mission.changeStatus(MissionStatus.AI_PROCESSING);

		when(missionRepository.save(mission)).thenReturn(mission);

		Mission result = missionService.failMission(mission, "Agent Plan failed");

		assertThat(result.getMissionStatus()).isEqualTo(MissionStatus.FAILED);
		assertThat(result.getFailReason()).isEqualTo("Agent Plan failed");
	}

	@Test
	@DisplayName("Gets mission by mission ID")
	void getMission_success() {
		Mission mission = createMission(1L);

		when(missionRepository.findById(1L)).thenReturn(Optional.of(mission));

		Mission result = missionService.getMission(1L);

		assertThat(result.getMissionId()).isEqualTo(1L);
	}

	@Test
	@DisplayName("Throws MISSION_NOT_FOUND when mission does not exist")
	void getMission_notFound() {
		when(missionRepository.findById(999L)).thenReturn(Optional.empty());

		assertThatThrownBy(() -> missionService.getMission(999L))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(MissionErrorCode.MISSION_NOT_FOUND));
	}

	@Test
	@DisplayName("markReady transitions mission from RECEIVED to READY via AI_PROCESSING")
	void markReady_success() {
		Mission mission = createMission(1L);

		when(missionRepository.findById(1L)).thenReturn(Optional.of(mission));
		when(missionRepository.save(mission)).thenReturn(mission);

		Mission result = missionService.markReady(1L);

		assertThat(result.getMissionStatus()).isEqualTo(MissionStatus.READY);
	}

	@Test
	@DisplayName("markInProgress transitions mission from READY to IN_PROGRESS")
	void markInProgress_success() {
		Mission mission = createMission(1L);
		mission.changeStatus(MissionStatus.AI_PROCESSING);
		mission.changeStatus(MissionStatus.READY);

		when(missionRepository.findById(1L)).thenReturn(Optional.of(mission));
		when(missionRepository.save(mission)).thenReturn(mission);

		Mission result = missionService.markInProgress(1L);

		assertThat(result.getMissionStatus()).isEqualTo(MissionStatus.IN_PROGRESS);
	}

	@Test
	@DisplayName("cancelMission transitions mission to CANCELED and saves failReason")
	void cancelMission_success() {
		Mission mission = createMission(1L);
		mission.changeStatus(MissionStatus.AI_PROCESSING);
		mission.changeStatus(MissionStatus.READY);

		when(missionRepository.findById(1L)).thenReturn(Optional.of(mission));
		when(missionRepository.save(mission)).thenReturn(mission);

		Mission result = missionService.cancelMission(1L, "취소 사유");

		assertThat(result.getMissionStatus()).isEqualTo(MissionStatus.CANCELED);
		assertThat(result.getFailReason()).isEqualTo("취소 사유");
	}

	@Test
	@DisplayName("cancelMission entity overload cancels mission and saves failReason")
	void cancelMission_entityOverload_success() {
		Mission mission = createMission(1L);
		mission.changeStatus(MissionStatus.AI_PROCESSING);
		mission.changeStatus(MissionStatus.READY);

		when(missionRepository.save(mission)).thenReturn(mission);

		Mission result = missionService.cancelMission(mission, "emergency stop");

		assertThat(result.getMissionStatus()).isEqualTo(MissionStatus.CANCELED);
		assertThat(result.getFailReason()).isEqualTo("emergency stop");
	}

	@Test
	@DisplayName("findLatestInProgressMission returns latest in-progress mission for session")
	void findLatestInProgressMission_success() {
		Mission mission = createMission(1L);
		mission.changeStatus(MissionStatus.AI_PROCESSING);
		mission.changeStatus(MissionStatus.READY);
		mission.changeStatus(MissionStatus.IN_PROGRESS);

		when(missionRepository.findTopBySessionIdAndMissionStatusOrderByUpdatedAtDesc(3001L, MissionStatus.IN_PROGRESS))
			.thenReturn(Optional.of(mission));

		Optional<Mission> result = missionService.findLatestInProgressMission(3001L);

		assertThat(result).contains(mission);
		verify(missionRepository).findTopBySessionIdAndMissionStatusOrderByUpdatedAtDesc(
			3001L,
			MissionStatus.IN_PROGRESS
		);
	}

	@Test
	@DisplayName("active delivery mission only matches DELIVER_OBJECT robot missions in active mission statuses")
	void hasActiveDeliveryMission_usesDeliveryMissionPolicy() {
		when(missionRepository.existsBySessionIdAndTaskTypeAndIntentAndMissionStatusIn(
			any(),
			any(),
			any(),
			any()
		)).thenReturn(true);

		boolean result = missionService.hasActiveDeliveryMission(3001L);

		ArgumentCaptor<Set<MissionStatus>> statusCaptor = ArgumentCaptor.forClass(Set.class);
		assertThat(result).isTrue();
		verify(missionRepository).existsBySessionIdAndTaskTypeAndIntentAndMissionStatusIn(
			eq(3001L),
			eq(TaskType.ROBOT_ACTION),
			eq(Intent.DELIVER_OBJECT),
			statusCaptor.capture()
		);
		assertThat(statusCaptor.getValue()).containsExactlyInAnyOrder(
			MissionStatus.RECEIVED,
			MissionStatus.AI_PROCESSING,
			MissionStatus.READY,
			MissionStatus.IN_PROGRESS
		);
	}

	private Mission createMission(Long missionId) {
		Mission mission = Mission.create(7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		setField(mission, "missionId", missionId);
		return mission;
	}

	private Mission createAgentPlanMission(Long missionId) {
		Mission mission = Mission.create(7001L, 3001L, TaskType.UNKNOWN, Intent.UNKNOWN, InputType.VOICE);
		setField(mission, "missionId", missionId);
		return mission;
	}
}
