package com.armi.project;

import com.armi.project.domain.bedstation.repository.BedStationRepository;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;
import com.armi.project.domain.quickaction.repository.QuickActionRepository;
import com.armi.project.domain.robot.repository.RobotRepository;
import com.armi.project.domain.session.repository.SessionRepository;
import com.armi.project.domain.tablet.repository.TabletRepository;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
@ActiveProfiles("test")
class ProjectApplicationTest {

	@MockitoBean
	TabletRepository tabletRepository;

	@MockitoBean
	BedStationRepository bedStationRepository;

	@MockitoBean
	MissionRepository missionRepository;

	@MockitoBean
	NurseCallRepository nurseCallRepository;

	@MockitoBean
	QuickActionRepository quickActionRepository;

	@MockitoBean
	RobotRepository robotRepository;

	@MockitoBean
	SessionRepository sessionRepository;

	@Test
	void contextLoads() {
	}
}
