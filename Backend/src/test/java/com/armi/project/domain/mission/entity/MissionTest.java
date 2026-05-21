package com.armi.project.domain.mission.entity;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.mission.exception.MissionErrorCode;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class MissionTest {

	private Mission createMission() {
		return Mission.create(1L, 1L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
	}

	@Test
	@DisplayName("정상 전이: RECEIVED → AI_PROCESSING")
	void changeStatus_validTransition() {
		Mission mission = createMission();

		mission.changeStatus(MissionStatus.AI_PROCESSING);

		assertThat(mission.getMissionStatus()).isEqualTo(MissionStatus.AI_PROCESSING);
	}

	@Test
	@DisplayName("허용되지 않은 전이 시 BusinessException이 발생한다")
	void changeStatus_invalidTransition_throwsBusinessException() {
		Mission mission = createMission();

		assertThatThrownBy(() -> mission.changeStatus(MissionStatus.IN_PROGRESS))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(MissionErrorCode.INVALID_STATUS_TRANSITION));
	}

	@Test
	@DisplayName("역행 전이 시 BusinessException이 발생한다")
	void changeStatus_reverseTransition_throwsBusinessException() {
		Mission mission = createMission();
		mission.changeStatus(MissionStatus.AI_PROCESSING);

		assertThatThrownBy(() -> mission.changeStatus(MissionStatus.RECEIVED))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(MissionErrorCode.INVALID_STATUS_TRANSITION));
	}

	@Test
	@DisplayName("종료 상태에서 추가 전이 시 BusinessException이 발생한다")
	void changeStatus_fromTerminal_throwsBusinessException() {
		Mission mission = createMission();
		mission.changeStatus(MissionStatus.FAILED);

		assertThatThrownBy(() -> mission.changeStatus(MissionStatus.AI_PROCESSING))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(MissionErrorCode.INVALID_STATUS_TRANSITION));
	}

	@Test
	@DisplayName("동일 상태로 전이 시 BusinessException이 발생한다")
	void changeStatus_sameState_throwsBusinessException() {
		Mission mission = createMission();

		assertThatThrownBy(() -> mission.changeStatus(MissionStatus.RECEIVED))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(MissionErrorCode.INVALID_STATUS_TRANSITION));
	}

	@Test
	@DisplayName("진행 중 상태에서 fail() 호출 시 FAILED로 전이된다")
	void fail_fromValidState_setsFailedWithReason() {
		Mission mission = createMission();
		mission.changeStatus(MissionStatus.AI_PROCESSING);
		mission.changeStatus(MissionStatus.READY);
		mission.changeStatus(MissionStatus.IN_PROGRESS);

		mission.fail("로봇 연결 오류");

		assertThat(mission.getMissionStatus()).isEqualTo(MissionStatus.FAILED);
		assertThat(mission.getFailReason()).isEqualTo("로봇 연결 오류");
	}

	@Test
	@DisplayName("종료 상태에서 fail() 호출 시 BusinessException이 발생한다")
	void fail_fromTerminal_throwsBusinessException() {
		Mission mission = createMission();
		mission.changeStatus(MissionStatus.AI_PROCESSING);
		mission.changeStatus(MissionStatus.READY);
		mission.changeStatus(MissionStatus.IN_PROGRESS);
		mission.changeStatus(MissionStatus.COMPLETED);

		assertThatThrownBy(() -> mission.fail("종료 후 실패 시도"))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(MissionErrorCode.INVALID_STATUS_TRANSITION));
	}

	@Test
	@DisplayName("Mission 최초 생성 시 상태는 RECEIVED이다")
	void create_initialStatus_isReceived() {
		Mission mission = createMission();

		assertThat(mission.getMissionStatus()).isEqualTo(MissionStatus.RECEIVED);
	}

	@Test
	@DisplayName("UNKNOWN 작업 유형과 UNKNOWN 의도로 Mission을 생성할 수 있다")
	void create_unknownTaskTypeAndIntent_success() {
		Mission mission = Mission.create(1L, 1L, TaskType.UNKNOWN, Intent.UNKNOWN, InputType.VOICE);

		assertThat(mission.getTaskType()).isEqualTo(TaskType.UNKNOWN);
		assertThat(mission.getIntent()).isEqualTo(Intent.UNKNOWN);
		assertThat(mission.getMissionStatus()).isEqualTo(MissionStatus.RECEIVED);
	}

	@Test
	@DisplayName("READY 상태에서 cancel() 호출 시 CANCELED로 전이되고 failReason이 저장된다")
	void cancel_fromReadyState_setsCanceledWithReason() {
		Mission mission = createMission();
		mission.changeStatus(MissionStatus.AI_PROCESSING);
		mission.changeStatus(MissionStatus.READY);

		mission.cancel("사용자 취소");

		assertThat(mission.getMissionStatus()).isEqualTo(MissionStatus.CANCELED);
		assertThat(mission.getFailReason()).isEqualTo("사용자 취소");
	}

	@Test
	@DisplayName("종료 상태에서 cancel() 호출 시 BusinessException이 발생한다")
	void cancel_fromTerminal_throwsBusinessException() {
		Mission mission = createMission();
		mission.changeStatus(MissionStatus.AI_PROCESSING);
		mission.changeStatus(MissionStatus.READY);
		mission.changeStatus(MissionStatus.IN_PROGRESS);
		mission.changeStatus(MissionStatus.COMPLETED);

		assertThatThrownBy(() -> mission.cancel("취소 시도"))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(MissionErrorCode.INVALID_STATUS_TRANSITION));
	}
}
