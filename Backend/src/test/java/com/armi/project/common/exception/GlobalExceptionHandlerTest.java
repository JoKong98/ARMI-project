package com.armi.project.common.exception;

import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.domain.bedstation.repository.BedStationRepository;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;
import com.armi.project.domain.patient.repository.PatientRepository;
import com.armi.project.domain.patientinquiry.repository.PatientInquiryRepository;
import com.armi.project.domain.prohibiteditem.repository.ProhibitedItemRepository;
import com.armi.project.domain.request.repository.RequestRepository;
import com.armi.project.domain.robot.repository.RobotRepository;
import com.armi.project.domain.session.repository.SessionRepository;
import com.armi.project.domain.tablet.repository.TabletRepository;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@ActiveProfiles("test")
class GlobalExceptionHandlerTest {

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
	PatientRepository patientRepository;

	@MockitoBean
	RobotRepository robotRepository;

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

	@Autowired
	void setUp(WebApplicationContext context) {
		this.mockMvc = MockMvcBuilders
			.webAppContextSetup(context)
			.apply(springSecurity())
			.build();
	}

	@Test
	@WithMockUser
	@DisplayName("BusinessException 은 ErrorCode 의 status, code, message 를 반환한다")
	void businessException_returnsErrorResponse() throws Exception {
		mockMvc.perform(get("/test/handler/business-error"))
			.andExpect(status().isForbidden())
			.andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
			.andExpect(jsonPath("$.status").value(403))
			.andExpect(jsonPath("$.code").value("AUTH_002"))
			.andExpect(jsonPath("$.message").value("접근 권한이 없습니다."))
			.andExpect(jsonPath("$.path").value("/test/handler/business-error"));
	}

	@Test
	@WithMockUser
	@DisplayName("@Valid 검증 실패 시 400 과 모든 fieldErrors 목록을 반환한다")
	void validationException_returnsAllFieldErrors() throws Exception {
		mockMvc.perform(post("/test/handler/validation")
				.contentType(MediaType.APPLICATION_JSON)
				.content("{}"))
			.andExpect(status().isBadRequest())
			.andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
			.andExpect(jsonPath("$.status").value(400))
			.andExpect(jsonPath("$.code").value("COMMON_400"))
			.andExpect(jsonPath("$.fieldErrors").isArray())
			.andExpect(jsonPath("$.fieldErrors.length()").value(2));
	}

	@Test
	@WithMockUser
	@DisplayName("잘못된 JSON 본문은 400 MESSAGE_NOT_READABLE 을 반환한다")
	void messageNotReadable_returns400() throws Exception {
		mockMvc.perform(post("/test/handler/validation")
				.contentType(MediaType.APPLICATION_JSON)
				.content("invalid-json"))
			.andExpect(status().isBadRequest())
			.andExpect(jsonPath("$.status").value(400))
			.andExpect(jsonPath("$.code").value("COMMON_400_BODY"));
	}

	@Test
	@WithMockUser
	@DisplayName("지원하지 않는 HTTP 메서드는 405 를 반환한다")
	void methodNotAllowed_returns405() throws Exception {
		mockMvc.perform(post("/test/handler/business-error"))
			.andExpect(status().isMethodNotAllowed())
			.andExpect(jsonPath("$.status").value(405))
			.andExpect(jsonPath("$.code").value("COMMON_405"));
	}

	@Test
	@WithMockUser
	@DisplayName("처리되지 않은 예외는 500 INTERNAL_SERVER_ERROR 를 반환한다")
	void unhandledException_returns500() throws Exception {
		mockMvc.perform(get("/test/handler/server-error"))
			.andExpect(status().isInternalServerError())
			.andExpect(jsonPath("$.status").value(500))
			.andExpect(jsonPath("$.code").value("COMMON_500"));
	}
}
