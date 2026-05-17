package com.armi.project.domain.mission.repository;

import static org.assertj.core.api.Assertions.assertThat;

import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
import java.util.Set;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.TestPropertySource;

import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.robotactionlog.entity.RobotActionLog;
import com.armi.project.domain.robotactionlog.entity.RobotActionType;
import com.armi.project.domain.robotactionlog.repository.RobotActionLogRepository;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.repository.SessionRepository;

@DataJpaTest
@TestPropertySource(properties = { 
	"spring.flyway.enabled=false", 
	"spring.jpa.hibernate.ddl-auto=create" 
})
class MissionRepositoryTest {

	@Autowired
	private MissionRepository missionRepository;

	@Autowired
	private SessionRepository sessionRepository;

	@Autowired
	private RobotActionLogRepository robotActionLogRepository;

	@Test
	@DisplayName("missionId가 존재하고 연결된 session이 있으면 tabletId를 반환한다")
	void findSessionTabletIdByMissionId_ReturnsTabletId_WhenMissionExists() {
		// given
		Session session = Session.create(100L, "TAB-01", null);
		sessionRepository.save(session);

		Mission mission = Mission.create(1L, session.getSessionId(), TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.TEXT);
		missionRepository.save(mission);

		// when
		Optional<String> tabletId = missionRepository.findSessionTabletIdByMissionId(mission.getMissionId());

		// then
		assertThat(tabletId).isPresent();
		assertThat(tabletId.get()).isEqualTo("TAB-01");
	}

	@Test
	@DisplayName("missionId가 존재하지 않으면 Optional.empty()를 반환한다")
	void findSessionTabletIdByMissionId_ReturnsEmpty_WhenMissionNotFound() {
		// when
		Optional<String> tabletId = missionRepository.findSessionTabletIdByMissionId(9999L);

		// then
		assertThat(tabletId).isEmpty();
	}

	@Test
	@DisplayName("mission은 있지만 연결된 session이 존재하지 않으면 Optional.empty()를 반환한다")
	void findSessionTabletIdByMissionId_ReturnsEmpty_WhenSessionNotFound() {
		// given
		Mission mission = Mission.create(1L, 9999L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.TEXT);
		missionRepository.save(mission);

		// when
		Optional<String> tabletId = missionRepository.findSessionTabletIdByMissionId(mission.getMissionId());

		// then
		assertThat(tabletId).isEmpty();
	}

	@Test
	@DisplayName("robotId 기준 활성 ROBOT_ACTION 미션만 조회한다")
	void findActiveRobotMissionsByRobotId_returnsOnlyRobotActionMissionForRobot() {
		Mission robotMission = saveMission(1L, MissionStatus.IN_PROGRESS, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT);
		Mission otherRobotMission = saveMission(2L, MissionStatus.IN_PROGRESS, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT);
		Mission smallTalkMission = saveMission(3L, MissionStatus.IN_PROGRESS, TaskType.SMALL_TALK, Intent.SMALL_TALK);
		robotActionLogRepository.save(RobotActionLog.create(robotMission.getMissionId(), "ROB-001", RobotActionType.PICK_AND_PLACE));
		robotActionLogRepository.save(RobotActionLog.create(otherRobotMission.getMissionId(), "ROB-002", RobotActionType.PICK_AND_PLACE));
		robotActionLogRepository.save(RobotActionLog.create(smallTalkMission.getMissionId(), "ROB-001", RobotActionType.PICK_AND_PLACE));

		List<Mission> result = missionRepository.findActiveRobotMissionsByRobotId(
			"ROB-001",
			TaskType.ROBOT_ACTION,
			Set.of(Intent.DELIVER_OBJECT, Intent.RETURN_HOME),
			Set.of(MissionStatus.READY, MissionStatus.IN_PROGRESS)
		);

		assertThat(result).extracting(Mission::getMissionId).containsExactly(robotMission.getMissionId());
	}

	@Test
	@DisplayName("RobotActionLog 생성 시간이 timeout 기준을 넘은 로봇 작동 미션만 후보로 조회한다")
	void findTimedOutRobotMissionCandidates_returnsOnlyTimedOutRobotOperationMissions() {
		OffsetDateTime old = OffsetDateTime.now().minusMinutes(3);
		OffsetDateTime recent = OffsetDateTime.now().minusSeconds(30);
		Mission timedOut = saveMission(1L, MissionStatus.IN_PROGRESS, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT);
		Mission recentMission = saveMission(2L, MissionStatus.IN_PROGRESS, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT);
		Mission nonRobot = saveMission(3L, MissionStatus.IN_PROGRESS, TaskType.INFO_REQUEST, Intent.INFO_REQUEST);
		RobotActionLog timedOutLog = RobotActionLog.create(timedOut.getMissionId(), "ROB-001", RobotActionType.PICK_AND_PLACE);
		RobotActionLog recentLog = RobotActionLog.create(recentMission.getMissionId(), "ROB-001", RobotActionType.PICK_AND_PLACE);
		RobotActionLog nonRobotLog = RobotActionLog.create(nonRobot.getMissionId(), "ROB-001", RobotActionType.PICK_AND_PLACE);
		setField(timedOutLog, "createdAt", old);
		setField(recentLog, "createdAt", recent);
		setField(nonRobotLog, "createdAt", old);
		robotActionLogRepository.saveAll(List.of(timedOutLog, recentLog, nonRobotLog));

		List<Mission> result = missionRepository.findTimedOutRobotMissionCandidates(
			OffsetDateTime.now().minusMinutes(2),
			TaskType.ROBOT_ACTION,
			Set.of(Intent.DELIVER_OBJECT, Intent.RETURN_HOME),
			Set.of(MissionStatus.READY, MissionStatus.IN_PROGRESS)
		);

		assertThat(result).extracting(Mission::getMissionId).containsExactly(timedOut.getMissionId());
	}

	@Test
	@DisplayName("조건부 FAILED update는 활성 로봇 미션만 변경하고 terminal 미션은 변경하지 않는다")
	void failActiveRobotMission_updatesOnlyFailableRobotMission() {
		Mission active = saveMission(1L, MissionStatus.IN_PROGRESS, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT);
		Mission completed = saveMission(2L, MissionStatus.COMPLETED, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT);

		int updated = missionRepository.failActiveRobotMission(
			active.getMissionId(),
			TaskType.ROBOT_ACTION,
			Set.of(Intent.DELIVER_OBJECT, Intent.RETURN_HOME),
			Set.of(MissionStatus.READY, MissionStatus.IN_PROGRESS),
			MissionStatus.FAILED,
			"timeout",
			OffsetDateTime.now()
		);
		int terminalUpdated = missionRepository.failActiveRobotMission(
			completed.getMissionId(),
			TaskType.ROBOT_ACTION,
			Set.of(Intent.DELIVER_OBJECT, Intent.RETURN_HOME),
			Set.of(MissionStatus.READY, MissionStatus.IN_PROGRESS),
			MissionStatus.FAILED,
			"timeout",
			OffsetDateTime.now()
		);

		assertThat(updated).isEqualTo(1);
		assertThat(terminalUpdated).isZero();
		assertThat(missionRepository.findById(active.getMissionId()).orElseThrow().getMissionStatus())
			.isEqualTo(MissionStatus.FAILED);
		assertThat(missionRepository.findById(completed.getMissionId()).orElseThrow().getMissionStatus())
			.isEqualTo(MissionStatus.COMPLETED);
	}

	private Mission saveMission(
		Long requestId,
		MissionStatus status,
		TaskType taskType,
		Intent intent
	) {
		Mission mission = Mission.create(requestId, 3001L + requestId, taskType, intent, InputType.TEXT);
		setField(mission, "missionStatus", status);
		return missionRepository.save(mission);
	}
}
