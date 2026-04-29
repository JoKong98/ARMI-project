package com.armi.project.common.config;

import com.armi.project.domain.bedstation.repository.BedStationRepository;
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

import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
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
}
