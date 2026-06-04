package com.armi.project.domain.request.controller;

import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.CommonErrorCode;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.common.security.refresh.StaffRefreshTokenStore;
import com.armi.project.domain.bedstation.repository.BedStationRepository;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.nursecall.repository.NurseCallReadRepository;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;
import com.armi.project.domain.patient.repository.PatientRepository;
import com.armi.project.domain.patientinquiry.repository.PatientInquiryRepository;
import com.armi.project.domain.prohibiteditem.repository.ProhibitedItemRepository;
import com.armi.project.domain.request.dto.response.RequestStatusResponse;
import com.armi.project.domain.request.facade.RequestStatusFacade;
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
import org.springframework.http.HttpHeaders;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

@SpringBootTest
@ActiveProfiles("test")
class RequestStatusControllerTest {

	private MockMvc mockMvc;

	@Autowired
	private JwtProvider jwtProvider;

	@MockitoBean
	private RequestStatusFacade requestStatusFacade;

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
	private StaffRepository staffRepository;

	@MockitoBean
	private StaffDeviceTokenRepository staffDeviceTokenRepository;

	@MockitoBean
	private PatientMemoryRepository patientMemoryRepository;

	@MockitoBean
	private StaffRefreshTokenStore staffRefreshTokenStore;

	@Autowired
	void setUp(WebApplicationContext context) {
		this.mockMvc = MockMvcBuilders
			.webAppContextSetup(context)
			.apply(springSecurity())
			.build();
	}

	@Test
	@DisplayName("tablet token으로 request fallback 조회에 성공한다")
	void getRequestStatus_withTabletToken_returnsRequestStatus() throws Exception {
		when(requestStatusFacade.getRequestStatus(7001L)).thenReturn(new RequestStatusResponse(
			7001L,
			3001L,
			"COMPLETED",
			new RequestStatusResponse.MissionSummary(5001L, "IN_PROGRESS", "ROBOT_ACTION", "DELIVER_OBJECT"),
			new RequestStatusResponse.LatestMessage(11001L, "물 가져다줘", "물을 가져다드릴게요."),
			null
		));

		mockMvc.perform(get("/api/v1/requests/7001")
				.header(HttpHeaders.AUTHORIZATION, "Bearer " + jwtProvider.issueTabletToken("TAB-001", 1L, 10L)))
			.andExpect(status().isOk())
			.andExpect(jsonPath("$.success").value(true))
			.andExpect(jsonPath("$.data.requestId").value(7001))
			.andExpect(jsonPath("$.data.sessionId").value(3001))
			.andExpect(jsonPath("$.data.requestStatus").value("COMPLETED"))
			.andExpect(jsonPath("$.data.mission.missionId").value(5001))
			.andExpect(jsonPath("$.data.mission.missionStatus").value("IN_PROGRESS"))
			.andExpect(jsonPath("$.data.latestMessage.chatMessageId").value(11001))
			.andExpect(jsonPath("$.data.latestMessage.userText").value("물 가져다줘"))
			.andExpect(jsonPath("$.data.failReason").doesNotExist());
	}

	@Test
	@DisplayName("requestId가 없으면 404를 반환한다")
	void getRequestStatus_notFound_returns404() throws Exception {
		when(requestStatusFacade.getRequestStatus(9999L))
			.thenThrow(new BusinessException(CommonErrorCode.RESOURCE_NOT_FOUND));

		mockMvc.perform(get("/api/v1/requests/9999")
				.header(HttpHeaders.AUTHORIZATION, "Bearer " + jwtProvider.issueTabletToken("TAB-001", 1L, 10L)))
			.andExpect(status().isNotFound())
			.andExpect(jsonPath("$.code").value("COMMON_404"));
	}

	@Test
	@DisplayName("token이 없으면 request fallback 조회는 401을 반환한다")
	void getRequestStatus_withoutToken_returnsUnauthorized() throws Exception {
		mockMvc.perform(get("/api/v1/requests/7001"))
			.andExpect(status().isUnauthorized());
	}
}
