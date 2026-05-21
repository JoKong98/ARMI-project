package com.armi.project.agent.client;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.client.ExpectedCount.once;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withServerError;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import com.armi.project.agent.config.AgentProperties;
import com.armi.project.agent.dto.response.AgentHealthResponse;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.common.monitoring.AgentMetricsRecorder;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

class AgentHealthClientTest {

	private MockRestServiceServer server;
	private AgentHealthClient agentHealthClient;

	@BeforeEach
	void setUp() {
		RestClient.Builder restClientBuilder = RestClient.builder();
		server = MockRestServiceServer.bindTo(restClientBuilder).build();
		AgentProperties agentProperties = new AgentProperties(
			"http://agent.test",
			null,
			"internal-token",
			"internal-token",
			"/internal/api/v1/agent/memory/session",
			null,
			null
		);
		agentHealthClient = new AgentHealthClient(
			agentProperties,
			restClientBuilder,
			new AgentMetricsRecorder(new SimpleMeterRegistry())
		);
	}

	@Test
	@DisplayName("Agent Health API를 호출하고 READY 응답을 반환한다")
	void checkAgentHealth_ready() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/health"))
			.andExpect(method(HttpMethod.GET))
			.andExpect(header("X-Internal-Token", "internal-token"))
			.andRespond(withSuccess("""
				{
				  "success": true,
				  "data": {
				    "agentStatus": "READY",
				    "ready": true,
				    "version": "agent-v1",
				    "modelStatus": "READY",
				    "toolClientStatus": "READY",
				    "schemaStatus": "READY",
				    "checkedAt": "2026-04-24T10:30:00+09:00"
				  },
				  "error": null
				}
				""", MediaType.APPLICATION_JSON));

		AgentHealthResponse response = agentHealthClient.checkAgentHealth();

		assertThat(response.success()).isTrue();
		assertThat(response.data().agentStatus()).isEqualTo("READY");
		assertThat(agentHealthClient.isAgentReady(response)).isTrue();
		server.verify();
	}

	@Test
	@DisplayName("503 응답은 Agent Health 응답으로 반환하고 ready false로 판단한다")
	void checkAgentHealth_notReady() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/health"))
			.andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE)
				.contentType(MediaType.APPLICATION_JSON)
				.body("""
					{
					  "success": false,
					  "data": {
					    "agentStatus": "NOT_READY",
					    "ready": false,
					    "version": "agent-v1",
					    "modelStatus": "NOT_READY",
					    "toolClientStatus": "READY",
					    "schemaStatus": "READY",
					    "checkedAt": "2026-04-24T10:30:00+09:00"
					  },
					  "error": {
					    "code": "AGENT_NOT_READY",
					    "message": "Agent가 아직 요청을 처리할 수 없습니다."
					  }
					}
					"""));

		AgentHealthResponse response = agentHealthClient.checkAgentHealth();

		assertThat(response.success()).isFalse();
		assertThat(response.error().code()).isEqualTo("AGENT_NOT_READY");
		assertThat(agentHealthClient.isAgentReady(response)).isFalse();
		server.verify();
	}

	@Test
	@DisplayName("401 응답은 내부 토큰 오류 예외로 변환한다")
	void checkAgentHealth_invalidInternalToken() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/health"))
			.andRespond(withStatus(HttpStatus.UNAUTHORIZED));

		assertThatThrownBy(() -> agentHealthClient.checkAgentHealth())
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.INVALID_INTERNAL_TOKEN));
		server.verify();
	}

	@Test
	@DisplayName("응답 스키마가 올바르지 않으면 INVALID_RESPONSE 예외가 발생한다")
	void checkAgentHealth_invalidResponse() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/health"))
			.andRespond(withSuccess("{}", MediaType.APPLICATION_JSON));

		assertThatThrownBy(() -> agentHealthClient.checkAgentHealth())
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.INVALID_RESPONSE));
		server.verify();
	}

	@Test
	@DisplayName("Agent 서버 오류는 HEALTH_CHECK_FAILED 예외로 변환한다")
	void checkAgentHealth_serverError() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/health"))
			.andRespond(withServerError());

		assertThatThrownBy(() -> agentHealthClient.checkAgentHealth())
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.HEALTH_CHECK_FAILED));
		server.verify();
	}

	@Test
	@DisplayName("baseUrl 설정이 비어 있으면 HEALTH_CHECK_FAILED 예외가 발생한다")
	void createClient_blankBaseUrl() {
		AgentProperties agentProperties = new AgentProperties(
			" ",
			null,
			"internal-token",
			"internal-token",
			"/internal/api/v1/agent/memory/session",
			null,
			null
		);

		assertThatThrownBy(() -> new AgentHealthClient(
				agentProperties,
				RestClient.builder(),
				new AgentMetricsRecorder(new SimpleMeterRegistry())
			))
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.HEALTH_CHECK_FAILED));
	}

	@Test
	@DisplayName("internalToken 설정이 비어 있으면 INVALID_INTERNAL_TOKEN 예외가 발생한다")
	void createClient_blankInternalToken() {
		AgentProperties agentProperties = new AgentProperties(
			"http://agent.test",
			null,
			" ",
			"internal-token",
			"/internal/api/v1/agent/memory/session",
			null,
			null
		);

		assertThatThrownBy(() -> new AgentHealthClient(
				agentProperties,
				RestClient.builder(),
				new AgentMetricsRecorder(new SimpleMeterRegistry())
			))
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.INVALID_INTERNAL_TOKEN));
	}
}
