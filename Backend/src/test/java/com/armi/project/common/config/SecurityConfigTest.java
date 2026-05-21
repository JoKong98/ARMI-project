package com.armi.project.common.config;

import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.common.security.internalapi.InternalApiConstants;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.common.security.refresh.StaffRefreshTokenStore;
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
import com.armi.project.domain.patientmemory.repository.PatientMemoryRepository;
import com.armi.project.domain.staff.repository.StaffDeviceTokenRepository;
import com.armi.project.domain.staff.repository.StaffRepository;
import com.armi.project.domain.tablet.repository.TabletRepository;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static org.mockito.Mockito.verify;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@ActiveProfiles("test")
class SecurityConfigTest {

	private MockMvc mockMvc;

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

	@Autowired
	JwtProvider jwtProvider;

	@Autowired
	void setUp(WebApplicationContext context) {
		this.mockMvc = MockMvcBuilders
			.webAppContextSetup(context)
			.apply(springSecurity())
			.build();
	}

	@Test
	@DisplayName("공개 경로는 인증 없이 200 을 반환한다")
	void publicPathIsAccessibleWithoutAuth() throws Exception {
		mockMvc.perform(get("/test/public"))
			.andExpect(status().isOk())
			.andExpect(content().string("public"));
	}

	@Test
	@DisplayName("STAFF login path is accessible without auth")
	void staffLoginPathIsAccessibleWithoutAuth() throws Exception {
		mockMvc.perform(post("/api/v1/staff/auth/login")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{}"))
			.andExpect(status().isBadRequest());
	}

	@Test
	@DisplayName("STAFF refresh path is accessible without auth")
	void staffRefreshPathIsAccessibleWithoutAuth() throws Exception {
		mockMvc.perform(post("/api/v1/staff/auth/refresh")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{}"))
			.andExpect(status().isBadRequest());
	}

	@Test
	@DisplayName("STAFF logout requires refresh token in request body")
	void staffLogoutRequiresRefreshTokenBody() throws Exception {
		String token = jwtProvider.issueStaffToken(1L, "staff01", "NURSE");

		mockMvc.perform(post("/api/v1/staff/auth/logout")
				.header("Authorization", "Bearer " + token)
				.contentType(MediaType.APPLICATION_JSON)
				.content("{}"))
			.andExpect(status().isBadRequest());
	}

	@Test
	@DisplayName("STAFF logout deletes refresh token and returns success")
	void staffLogoutDeletesRefreshTokenAndReturnsSuccess() throws Exception {
		String token = jwtProvider.issueStaffToken(1L, "staff01", "NURSE");

		mockMvc.perform(post("/api/v1/staff/auth/logout")
				.header("Authorization", "Bearer " + token)
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{"refreshToken":"refresh-token"}
					"""))
			.andExpect(status().isOk())
			.andExpect(jsonPath("$.success").value(true))
			.andExpect(jsonPath("$.data.loggedOut").value(true));

		verify(staffRefreshTokenStore).delete("refresh-token");
	}

	@Test
	@DisplayName("보호 경로는 인증 없이 호출 시 401 ApiResponse JSON 을 반환한다")
	void protectedPathReturnsUnauthorizedJson() throws Exception {
		mockMvc.perform(get("/test/protected"))
			.andExpect(status().isUnauthorized())
			.andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
			.andExpect(jsonPath("$.status").value(401))
			.andExpect(jsonPath("$.code").value("AUTH_001"))
			.andExpect(jsonPath("$.message").value("인증이 필요합니다."))
			.andExpect(jsonPath("$.path").value("/test/protected"));
	}

	@Test
	@DisplayName("정의되지 않은 경로도 인증 미수행 시 401 을 반환한다")
	void unknownPathRequiresAuthentication() throws Exception {
		mockMvc.perform(get("/some/random/api"))
			.andExpect(status().isUnauthorized())
			.andExpect(jsonPath("$.status").value(401))
			.andExpect(jsonPath("$.code").value("AUTH_001"));
	}

	@Test
	@DisplayName("TABLET 토큰은 태블릿 권한 경로에 접근할 수 있다")
	void tabletTokenCanAccessTabletPath() throws Exception {
		String token = jwtProvider.issueTabletToken("TAB-001", 1L, 1L);

		mockMvc.perform(get("/api/v1/tablets/test")
				.header("Authorization", "Bearer " + token))
			.andExpect(status().isOk())
			.andExpect(content().string("tablet"));
	}

	@Test
	@DisplayName("Return Home 태블릿 경로는 토큰 없이 호출하면 401 JSON 응답을 반환한다")
	void returnHome_unauthenticated_returns401() throws Exception {
		mockMvc.perform(post("/api/v1/tablets/TAB-001/return-home"))
			.andExpect(status().isUnauthorized())
			.andExpect(jsonPath("$.status").value(401))
			.andExpect(jsonPath("$.code").value("AUTH_001"));
	}

	@Test
	@DisplayName("TABLET 토큰은 스태프 권한 경로에 접근할 수 없다")
	void tabletTokenCannotAccessStaffPath() throws Exception {
		String token = jwtProvider.issueTabletToken("TAB-001", 1L, 1L);

		mockMvc.perform(get("/api/v1/staff/test")
				.header("Authorization", "Bearer " + token))
			.andExpect(status().isForbidden())
			.andExpect(jsonPath("$.status").value(403))
			.andExpect(jsonPath("$.code").value("AUTH_002"));
	}

	@Test
	@DisplayName("STAFF 토큰은 스태프 권한 경로에 접근할 수 있다")
	void staffTokenCanAccessStaffPath() throws Exception {
		String token = jwtProvider.issueStaffToken(1L, "staff01", "NURSE");

		mockMvc.perform(get("/api/v1/staff/test")
				.header("Authorization", "Bearer " + token))
			.andExpect(status().isOk())
			.andExpect(content().string("staff"));
	}

	@Test
	@DisplayName("유효하지 않은 토큰은 401 JSON 응답을 반환한다")
	void invalidTokenReturnsUnauthorizedJson() throws Exception {
		mockMvc.perform(get("/api/v1/tablets/test")
				.header("Authorization", "Bearer invalid-token"))
			.andExpect(status().isUnauthorized())
			.andExpect(jsonPath("$.status").value(401))
			.andExpect(jsonPath("$.code").value("AUTH_001"));
	}

	@Test
	@DisplayName("Agent Tool API는 내부 토큰 없이 호출 시 401 응답을 반환한다")
	void agentToolPathWithoutInternalTokenReturnsUnauthorizedJson() throws Exception {
		mockMvc.perform(get("/internal/api/v1/agent-tools/test"))
			.andExpect(status().isUnauthorized())
			.andExpect(jsonPath("$.status").value(401))
			.andExpect(jsonPath("$.code").value("AUTH_001"));
	}

	@Test
	@DisplayName("Agent Tool API는 잘못된 내부 토큰으로 호출 시 401 응답을 반환한다")
	void agentToolPathWithInvalidInternalTokenReturnsUnauthorizedJson() throws Exception {
		mockMvc.perform(get("/internal/api/v1/agent-tools/test")
				.header(InternalApiConstants.HEADER_NAME, "invalid-internal-token"))
			.andExpect(status().isUnauthorized())
			.andExpect(jsonPath("$.status").value(401))
			.andExpect(jsonPath("$.code").value("AUTH_001"));
	}

	@Test
	@DisplayName("Agent Tool API는 JWT 인증만으로 호출 시 401 응답을 반환한다")
	void agentToolPathWithJwtOnlyReturnsUnauthorizedJson() throws Exception {
		String token = jwtProvider.issueStaffToken(1L, "staff01", "NURSE");

		mockMvc.perform(get("/internal/api/v1/agent-tools/test")
				.header("Authorization", "Bearer " + token))
			.andExpect(status().isUnauthorized())
			.andExpect(jsonPath("$.status").value(401))
			.andExpect(jsonPath("$.code").value("AUTH_001"));
	}

	@Test
	@DisplayName("Agent Tool API는 올바른 내부 토큰으로 호출 시 접근할 수 있다")
	void agentToolPathWithValidInternalTokenIsAccessible() throws Exception {
		mockMvc.perform(get("/internal/api/v1/agent-tools/test")
				.header(InternalApiConstants.HEADER_NAME, "test-inbound-token"))
			.andExpect(status().isOk())
			.andExpect(content().string("agent-tool"));
	}
}
