package com.armi.project.agent.client;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.client.ExpectedCount.once;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.jsonPath;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import java.time.OffsetDateTime;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import com.armi.project.agent.config.AgentProperties;
import com.armi.project.agent.dto.request.AgentSessionMemoryRequest;
import com.armi.project.common.security.internalapi.InternalApiConstants;

class AgentSessionMemoryClientTest {

	private MockRestServiceServer server;
	private AgentSessionMemoryClient agentSessionMemoryClient;

	@BeforeEach
	void setUp() {
		RestClient.Builder restClientBuilder = RestClient.builder();
		server = MockRestServiceServer.bindTo(restClientBuilder).build();
		AgentProperties agentProperties = new AgentProperties(
			"http://agent.test",
			"http://memory-worker.test",
			"internal-token",
			"internal-token",
			"/internal/api/v1/agent/memory/session",
			null,
			null
		);
		agentSessionMemoryClient = new AgentSessionMemoryClient(agentProperties, restClientBuilder);
	}

	@Test
	@DisplayName("Agent memory API에 세션 대화 원문을 POST한다")
	void requestMemoryExtraction_success() {
		server.expect(once(), requestTo("http://memory-worker.test/internal/api/v1/agent/memory/session"))
			.andExpect(method(HttpMethod.POST))
			.andExpect(header(InternalApiConstants.HEADER_NAME, "internal-token"))
			.andExpect(content().contentType(MediaType.APPLICATION_JSON))
			.andExpect(jsonPath("$.sessionId").value(3001))
			.andExpect(jsonPath("$.patientId").value(101))
			.andExpect(jsonPath("$.tabletId").value("TAB-05"))
			.andExpect(jsonPath("$.messages[0].speaker").value("USER"))
			.andExpect(jsonPath("$.messages[1].speaker").value("AI"))
			.andRespond(withSuccess());

		boolean result = agentSessionMemoryClient.requestMemoryExtraction(createRequest());

		assertThat(result).isTrue();
		server.verify();
	}

	@Test
	@DisplayName("Agent memory API 실패는 false로 반환한다")
	void requestMemoryExtraction_agentError_returnsFalse() {
		server.expect(once(), requestTo("http://memory-worker.test/internal/api/v1/agent/memory/session"))
			.andRespond(withServerError());

		boolean result = agentSessionMemoryClient.requestMemoryExtraction(createRequest());

		assertThat(result).isFalse();
		server.verify();
	}

	private AgentSessionMemoryRequest createRequest() {
		return new AgentSessionMemoryRequest(
			3001L,
			101L,
			"TAB-05",
			12L,
			OffsetDateTime.parse("2026-05-13T09:00:00+09:00"),
			OffsetDateTime.parse("2026-05-13T10:30:00+09:00"),
			List.of(
				new AgentSessionMemoryRequest.Message(
					9001L,
					7001L,
					"USER",
					"물 말고 주스",
					null,
					null,
					OffsetDateTime.parse("2026-05-13T10:00:00+09:00")
				),
				new AgentSessionMemoryRequest.Message(
					9001L,
					7001L,
					"AI",
					"주스를 가져다드릴게요.",
					"DELIVER_OBJECT",
					"ROBOT_ACTION",
					OffsetDateTime.parse("2026-05-13T10:00:03+09:00")
				)
			)
		);
	}
}
