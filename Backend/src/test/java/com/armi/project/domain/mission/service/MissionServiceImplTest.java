package com.armi.project.domain.mission.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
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
	@DisplayName("새 미션을 RECEIVED 상태로 생성한다")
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
	@DisplayName("Agent 계획용 미션을 UNKNOWN 작업 유형과 UNKNOWN 의도로 생성한다")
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
	@DisplayName("미션 상태를 AI_PROCESSING으로 변경하고 저장한다")
	void changeStatus_toAiProcessing_success() {
		Mission mission = createAgentPlanMission(1L);

		when(missionRepository.save(mission)).thenReturn(mission);

		Mission result = missionService.changeStatus(mission, MissionStatus.AI_PROCESSING);

		assertThat(result.getMissionStatus()).isEqualTo(MissionStatus.AI_PROCESSING);
	}

	@Test
	@DisplayName("Agent 실패 시 미션을 FAILED 상태로 변경하고 실패 사유를 저장한다")
	void failMission_fromAiProcessing_success() {
		Mission mission = createAgentPlanMission(1L);
		mission.changeStatus(MissionStatus.AI_PROCESSING);

		when(missionRepository.save(mission)).thenReturn(mission);

		Mission result = missionService.failMission(mission, "Agent Plan 호출 실패");

		assertThat(result.getMissionStatus()).isEqualTo(MissionStatus.FAILED);
		assertThat(result.getFailReason()).isEqualTo("Agent Plan 호출 실패");
	}

	@Test
	@DisplayName("미션 ID 기준으로 미션을 정상 조회한다")
	void getMission_success() {
		Mission mission = createMission(1L);

		when(missionRepository.findById(1L)).thenReturn(Optional.of(mission));

		Mission result = missionService.getMission(1L);

		assertThat(result.getMissionId()).isEqualTo(1L);
	}

	@Test
	@DisplayName("존재하지 않는 미션 ID이면 MISSION_NOT_FOUND 예외가 발생한다")
	void getMission_notFound() {
		when(missionRepository.findById(999L)).thenReturn(Optional.empty());

		assertThatThrownBy(() -> missionService.getMission(999L))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(MissionErrorCode.MISSION_NOT_FOUND));
	}

	@Test
	@DisplayName("requestId 기준으로 미션을 조회한다")
	void findMissionByRequestId_success() {
		Mission mission = createMission(1L);

		when(missionRepository.findByRequestId(7001L)).thenReturn(Optional.of(mission));

		Optional<Mission> result = missionService.findMissionByRequestId(7001L);

		assertThat(result).contains(mission);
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
