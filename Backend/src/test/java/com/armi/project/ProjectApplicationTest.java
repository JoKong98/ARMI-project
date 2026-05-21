package com.armi.project;

import com.armi.project.common.security.refresh.StaffRefreshTokenStore;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.domain.bedstation.repository.BedStationRepository;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.nursecall.repository.NurseCallReadRepository;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;
import com.armi.project.domain.patientinquiry.repository.PatientInquiryRepository;
import com.armi.project.domain.patient.repository.PatientRepository;
import com.armi.project.domain.prohibiteditem.repository.ProhibitedItemRepository;
import com.armi.project.domain.request.repository.RequestRepository;
import com.armi.project.domain.robot.repository.RobotRepository;
import com.armi.project.domain.robotactionlog.repository.RobotActionLogRepository;
import com.armi.project.domain.session.repository.SessionRepository;
import com.armi.project.domain.patientmemory.repository.PatientMemoryRepository;
import com.armi.project.domain.staff.repository.StaffDeviceTokenRepository;
import com.armi.project.domain.staff.repository.StaffRepository;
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
	NurseCallReadRepository nurseCallReadRepository;

	@MockitoBean
	PatientRepository patientRepository;

	@MockitoBean
	RobotRepository robotRepository;

	@MockitoBean
	RobotActionLogRepository robotActionLogRepository;

	@MockitoBean
	SessionRepository sessionRepository;

	@MockitoBean
	ChatMessageRepository chatMessageRepository;

	@MockitoBean
	PatientInquiryRepository patientInquiryRepository;

	@MockitoBean
	RequestRepository requestRepository;

	@MockitoBean
	ProhibitedItemRepository prohibitedItemRepository;

	@MockitoBean
	StaffRepository staffRepository;

	@MockitoBean
	StaffDeviceTokenRepository staffDeviceTokenRepository;

	@MockitoBean
	PatientMemoryRepository patientMemoryRepository;

	@MockitoBean
	StaffRefreshTokenStore staffRefreshTokenStore;

	@Test
	void contextLoads() {
	}
}
