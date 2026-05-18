package com.armi.project.domain.tablet.controller;

import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.util.ReflectionTestUtils.setField;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import com.armi.project.common.security.refresh.StaffRefreshTokenStore;
import com.armi.project.common.security.jwt.JwtConstants;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.domain.bedstation.entity.BedStation;
import com.armi.project.domain.bedstation.repository.BedStationRepository;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.nursecall.repository.NurseCallReadRepository;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;
import com.armi.project.domain.patient.entity.Patient;
import com.armi.project.domain.patient.entity.Sex;
import com.armi.project.domain.patient.repository.PatientRepository;
import com.armi.project.domain.patientinquiry.repository.PatientInquiryRepository;
import com.armi.project.domain.prohibiteditem.repository.ProhibitedItemRepository;
import com.armi.project.domain.request.repository.RequestRepository;
import com.armi.project.domain.robot.repository.RobotRepository;
import com.armi.project.domain.robotactionlog.repository.RobotActionLogRepository;
import com.armi.project.domain.session.repository.SessionRepository;
import com.armi.project.domain.tablet.entity.Tablet;
import com.armi.project.domain.tablet.repository.TabletRepository;
import com.armi.project.domain.patientmemory.repository.PatientMemoryRepository;
import com.armi.project.domain.staff.repository.StaffDeviceTokenRepository;
import com.armi.project.domain.staff.repository.StaffRepository;

@SpringBootTest
@ActiveProfiles("test")
class TabletVoiceRegistrationControllerTest {

	private MockMvc mockMvc;

	@Autowired
	private JwtProvider jwtProvider;

	@MockitoBean
	private TabletRepository tabletRepository;

	@MockitoBean
	private BedStationRepository bedStationRepository;

	@MockitoBean
	private MissionRepository missionRepository;

	@MockitoBean
	private NurseCallRepository nurseCallRepository;

	@MockitoBean
	private NurseCallReadRepository nurseCallReadRepository;

	@MockitoBean
	private PatientRepository patientRepository;

	@MockitoBean
	private RobotRepository robotRepository;

	@MockitoBean
	private RobotActionLogRepository robotActionLogRepository;

	@MockitoBean
	private SessionRepository sessionRepository;

	@MockitoBean
	private ChatMessageRepository chatMessageRepository;

	@MockitoBean
	private PatientInquiryRepository patientInquiryRepository;

	@MockitoBean
	private RequestRepository requestRepository;

	@MockitoBean
	private ProhibitedItemRepository prohibitedItemRepository;

	@MockitoBean
	StaffRepository staffRepository;

	@MockitoBean
	StaffDeviceTokenRepository staffDeviceTokenRepository;

	@MockitoBean
	PatientMemoryRepository patientMemoryRepository;

	@MockitoBean
	StaffRefreshTokenStore staffRefreshTokenStore;

	@Autowired
	void setUp(WebApplicationContext context) {
		this.mockMvc = MockMvcBuilders
			.webAppContextSetup(context)
			.apply(springSecurity())
			.build();
	}

	@Test
	@DisplayName("Valid tablet token and true body complete voice registration")
	void completeVoiceRegistration_success() throws Exception {
		Tablet tablet = Tablet.create("TAB-001", "HW-TAB-001");
		BedStation bedStation = BedStation.create("303", "1");
		bedStation.assignTablet("TAB-001");
		bedStation.assignPatient(1L);
		Patient patient = Patient.create("patient", 70, Sex.MALE);
		setField(patient, "patientId", 1L);

		when(tabletRepository.findById("TAB-001")).thenReturn(Optional.of(tablet));
		when(bedStationRepository.findByTabletId("TAB-001")).thenReturn(Optional.of(bedStation));
		when(patientRepository.findById(1L)).thenReturn(Optional.of(patient));

		mockMvc.perform(patch("/api/v1/tablets/TAB-001/voice-registration")
				.header(HttpHeaders.AUTHORIZATION, bearerToken("TAB-001", 1L, 10L))
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"voiceRegistered":true}
					"""))
			.andExpect(status().isOk())
			.andExpect(jsonPath("$.success").value(true))
			.andExpect(jsonPath("$.data.tabletId").value("TAB-001"))
			.andExpect(jsonPath("$.data.patientId").value(1))
			.andExpect(jsonPath("$.data.voiceRegistered").value(true))
			.andExpect(jsonPath("$.data.voiceState").value("IDLE"));
	}

	@Test
	@DisplayName("False voiceRegistered body returns 400")
	void completeVoiceRegistration_falseBody() throws Exception {
		mockMvc.perform(patch("/api/v1/tablets/TAB-001/voice-registration")
				.header(HttpHeaders.AUTHORIZATION, bearerToken("TAB-001", 1L, 10L))
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"voiceRegistered":false}
					"""))
			.andExpect(status().isBadRequest())
			.andExpect(jsonPath("$.code").value("COMMON_400"));
	}

	@Test
	@DisplayName("Different tablet token returns 403")
	void completeVoiceRegistration_tabletAccessDenied() throws Exception {
		mockMvc.perform(patch("/api/v1/tablets/TAB-001/voice-registration")
				.header(HttpHeaders.AUTHORIZATION, bearerToken("TAB-002", 1L, 10L))
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"voiceRegistered":true}
					"""))
			.andExpect(status().isForbidden())
			.andExpect(jsonPath("$.code").value("TABLET_403_ACCESS_DENIED"));
	}

	@Test
	@DisplayName("Already registered patient returns 409")
	void completeVoiceRegistration_alreadyRegistered() throws Exception {
		Tablet tablet = Tablet.create("TAB-001", "HW-TAB-001");
		BedStation bedStation = BedStation.create("303", "1");
		bedStation.assignTablet("TAB-001");
		bedStation.assignPatient(1L);
		Patient patient = Patient.create("patient", 70, Sex.MALE);
		patient.registerVoice();

		when(tabletRepository.findById("TAB-001")).thenReturn(Optional.of(tablet));
		when(bedStationRepository.findByTabletId("TAB-001")).thenReturn(Optional.of(bedStation));
		when(patientRepository.findById(1L)).thenReturn(Optional.of(patient));

		mockMvc.perform(patch("/api/v1/tablets/TAB-001/voice-registration")
				.header(HttpHeaders.AUTHORIZATION, bearerToken("TAB-001", 1L, 10L))
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"voiceRegistered":true}
					"""))
			.andExpect(status().isConflict())
			.andExpect(jsonPath("$.code").value("PATIENT_409_VOICE_ALREADY_REGISTERED"));
	}

	private String bearerToken(String tabletId, Long patientId, Long bedStationId) {
		return JwtConstants.BEARER_PREFIX + jwtProvider.issueTabletToken(tabletId, patientId, bedStationId);
	}
}
