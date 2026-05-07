package com.armi.project.domain.mission.repository;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.TestPropertySource;

import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.TaskType;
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
}
