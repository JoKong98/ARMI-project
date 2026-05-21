package com.armi.project.domain.tablet.controller;

import com.armi.project.common.security.refresh.StaffRefreshTokenStore;
import com.armi.project.common.security.jwt.JwtClaims;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.domain.bedstation.entity.BedStation;
import com.armi.project.domain.bedstation.repository.BedStationRepository;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.nursecall.repository.NurseCallReadRepository;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;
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
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import java.util.Optional;

import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@ActiveProfiles("test")
class TabletAuthControllerTest {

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
	@DisplayName("태블릿 setup 응답의 accessToken은 WebSocket CONNECT에 사용할 수 있는 TABLET 토큰이다")
	void setupTablet_returnsTokenUsableForWebSocketConnect() throws Exception {
		Tablet tablet = Tablet.create("TAB-001", "HW-TAB-001");
		BedStation bedStation = BedStation.create("303", "1");
		bedStation.assignTablet("TAB-001");
		bedStation.assignPatient(1L);
		bedStation.assignRobot("ROB-001");
		setField(bedStation, "bedStationId", 10L);

		when(tabletRepository.findById("TAB-001")).thenReturn(Optional.of(tablet));
		when(bedStationRepository.findByTabletId("TAB-001")).thenReturn(Optional.of(bedStation));

		MvcResult result = mockMvc.perform(post("/api/v1/tablets/auth/setup")
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"tabletId":"TAB-001","setupPassword":"hospital-setup-password"}
					"""))
			.andExpect(status().isOk())
			.andExpect(jsonPath("$.data.accessToken").isNotEmpty())
			.andExpect(jsonPath("$.data.tokenType").value("Bearer"))
			.andExpect(jsonPath("$.data.robotId").value("ROB-001"))
			.andReturn();

		String accessToken = com.jayway.jsonpath.JsonPath.read(
			result.getResponse().getContentAsString(),
			"$.data.accessToken"
		);
		JwtClaims claims = jwtProvider.validateToken(accessToken);

		org.assertj.core.api.Assertions.assertThat(claims.tokenType()).isEqualTo(TokenType.TABLET);
		org.assertj.core.api.Assertions.assertThat(claims.getStringClaim("tabletId")).isEqualTo("TAB-001");
		org.assertj.core.api.Assertions.assertThat(claims.getLongClaim("patientId")).isEqualTo(1L);
		org.assertj.core.api.Assertions.assertThat(claims.getLongClaim("bedStationId")).isEqualTo(10L);
		org.assertj.core.api.Assertions.assertThat(claims.getStringClaim("robotId")).isNull();
	}

	@Test
	@DisplayName("정상 요청 시 200과 accessToken이 포함된 응답을 반환한다")
	void setup_success() throws Exception {
		Tablet tablet = Tablet.create("TAB-001", "HW-TAB-001");
		BedStation bedStation = BedStation.create("303", "1");
		bedStation.assignTablet("TAB-001");
		bedStation.assignPatient(1L);
		bedStation.assignRobot("ROB-001");
		setField(bedStation, "bedStationId", 10L);

		when(tabletRepository.findById("TAB-001")).thenReturn(Optional.of(tablet));
		when(bedStationRepository.findByTabletId("TAB-001")).thenReturn(Optional.of(bedStation));

		mockMvc.perform(post("/api/v1/tablets/auth/setup")
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"tabletId":"TAB-001","setupPassword":"hospital-setup-password"}
					"""))
			.andExpect(status().isOk())
			.andExpect(jsonPath("$.success").value(true))
			.andExpect(jsonPath("$.data.tabletId").value("TAB-001"))
			.andExpect(jsonPath("$.data.patientId").value(1))
			.andExpect(jsonPath("$.data.accessToken").isNotEmpty())
			.andExpect(jsonPath("$.data.tokenType").value("Bearer"))
			.andExpect(jsonPath("$.data.expiresIn").value(86400))
			.andExpect(jsonPath("$.data.bedStationId").value(10))
			.andExpect(jsonPath("$.data.robotId").value("ROB-001"));
	}

	@Test
	@DisplayName("잘못된 setupPassword이면 401 INVALID_TABLET_SETUP_PASSWORD를 반환한다")
	void setup_invalidPassword() throws Exception {
		mockMvc.perform(post("/api/v1/tablets/auth/setup")
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"tabletId":"TAB-001","setupPassword":"wrong-password"}
					"""))
			.andExpect(status().isUnauthorized())
			.andExpect(jsonPath("$.code").value("AUTH_401_TABLET_SETUP_PW"));
	}

	@Test
	@DisplayName("존재하지 않는 tabletId이면 404 TABLET_NOT_FOUND를 반환한다")
	void setup_tabletNotFound() throws Exception {
		when(tabletRepository.findById("TAB-999")).thenReturn(Optional.empty());

		mockMvc.perform(post("/api/v1/tablets/auth/setup")
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"tabletId":"TAB-999","setupPassword":"hospital-setup-password"}
					"""))
			.andExpect(status().isNotFound())
			.andExpect(jsonPath("$.code").value("TABLET_404"));
	}

	@Test
	@DisplayName("BROKEN 상태 태블릿이면 409 INACTIVE_TABLET을 반환한다")
	void setup_inactiveTablet() throws Exception {
		Tablet tablet = Tablet.create("TAB-001", "HW-TAB-001");
		tablet.markBroken();

		when(tabletRepository.findById("TAB-001")).thenReturn(Optional.of(tablet));

		mockMvc.perform(post("/api/v1/tablets/auth/setup")
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"tabletId":"TAB-001","setupPassword":"hospital-setup-password"}
					"""))
			.andExpect(status().isConflict())
			.andExpect(jsonPath("$.code").value("TABLET_409_INACTIVE"));
	}

	@Test
	@DisplayName("태블릿에 연결된 병상 스테이션이 없으면 404 BED_STATION_NOT_FOUND를 반환한다")
	void setup_bedStationNotFound() throws Exception {
		Tablet tablet = Tablet.create("TAB-001", "HW-TAB-001");

		when(tabletRepository.findById("TAB-001")).thenReturn(Optional.of(tablet));
		when(bedStationRepository.findByTabletId("TAB-001")).thenReturn(Optional.empty());

		mockMvc.perform(post("/api/v1/tablets/auth/setup")
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"tabletId":"TAB-001","setupPassword":"hospital-setup-password"}
					"""))
			.andExpect(status().isNotFound())
			.andExpect(jsonPath("$.code").value("BED_STATION_404"));
	}

	@Test
	@DisplayName("환자가 매핑되지 않은 병상 스테이션이면 404 PATIENT_MAPPING_NOT_FOUND를 반환한다")
	void setup_patientNotMapped() throws Exception {
		Tablet tablet = Tablet.create("TAB-001", "HW-TAB-001");
		BedStation bedStation = BedStation.create("303", "1");
		bedStation.assignTablet("TAB-001");

		when(tabletRepository.findById("TAB-001")).thenReturn(Optional.of(tablet));
		when(bedStationRepository.findByTabletId("TAB-001")).thenReturn(Optional.of(bedStation));

		mockMvc.perform(post("/api/v1/tablets/auth/setup")
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"tabletId":"TAB-001","setupPassword":"hospital-setup-password"}
					"""))
			.andExpect(status().isNotFound())
			.andExpect(jsonPath("$.code").value("BED_STATION_404_PATIENT_MAPPING"));
	}
}
