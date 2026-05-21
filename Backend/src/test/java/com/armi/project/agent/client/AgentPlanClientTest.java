package com.armi.project.agent.client;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.client.ExpectedCount.once;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.jsonPath;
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
import com.armi.project.agent.dto.request.AgentPlanRequest;
import com.armi.project.agent.dto.response.AgentPlanResponse;
import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentState;
import com.armi.project.agent.dto.response.AgentPlanResponse.Urgency;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.agent.logging.AgentAuditLogger;
import com.armi.project.common.logging.SensitiveLogMasker;
import com.armi.project.common.monitoring.AgentMetricsRecorder;
import com.armi.project.common.security.internalapi.InternalApiConstants;
import com.fasterxml.jackson.databind.ObjectMapper;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

class AgentPlanClientTest {

	private MockRestServiceServer server;
	private AgentPlanClient agentPlanClient;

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
		agentPlanClient = new AgentPlanClient(
			agentProperties,
			restClientBuilder,
			new AgentMetricsRecorder(new SimpleMeterRegistry()),
			new AgentAuditLogger(new ObjectMapper(), new SensitiveLogMasker())
		);
	}

	@Test
	@DisplayName("Agent Plan API를 호출하고 실행 계획 응답을 반환한다")
	void call_success() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/plan"))
			.andExpect(method(HttpMethod.POST))
			.andExpect(header(InternalApiConstants.HEADER_NAME, "internal-token"))
			.andExpect(content().contentType(MediaType.APPLICATION_JSON))
			.andExpect(jsonPath("$.requestId").value(7001))
			.andExpect(jsonPath("$.sessionId").value(3001))
			.andExpect(jsonPath("$.tabletId").value("TAB-05"))
			.andExpect(jsonPath("$.patientId").value(101))
			.andExpect(jsonPath("$.inputType").value("VOICE"))
			.andExpect(jsonPath("$.utterance").value("물 말고 주스"))
			.andExpect(jsonPath("$.quickActionCode").value("JUICE"))
			.andExpect(jsonPath("$.quickButtonCode").doesNotExist())
			.andExpect(jsonPath("$.hasActiveMission").doesNotExist())
			.andExpect(jsonPath("$.hasActiveNurseCall").doesNotExist())
			.andExpect(jsonPath("$.conversationHistory").doesNotExist())
			.andExpect(jsonPath("$.metadata.bedStationId").value(12))
			.andExpect(jsonPath("$.metadata.roomCode").value("501"))
			.andExpect(jsonPath("$.metadata.bedNumber").value("A"))
			.andExpect(jsonPath("$.metadata.deviceId").value("DEVICE-001"))
			.andExpect(jsonPath("$.metadata.requestedAt").value("2026-05-06T12:30:00+09:00"))
			.andRespond(withSuccess("""
				{
				  "success": true,
				  "data": {
				    "requestId": 7001,
				    "sessionId": 3001,
				    "patientId": 101,
				    "agentState": "SUCCESS",
				    "taskType": "ROBOT_ACTION",
				    "intent": "DELIVER_OBJECT",
				    "intentConfidence": 0.94,
				    "urgency": "NORMAL",
				    "problemDefinition": "환자가 기존 물 요청을 주스로 변경해 달라고 요청했다.",
				    "replaceActiveRobotMission": false,
				    "requiresConfirmation": false,
				    "confirmationQuestion": null,
				    "responseText": "알겠습니다. 주스를 가져다드릴게요.",
				    "actionPlan": [
				      {
				        "actionId": "ACT-001",
				        "actionType": "SAVE_REQUEST_MISSION",
				        "actionCategory": "SAVE",
				        "executionMode": "SYNC",
				        "payloadRef": "requestRecordPayload",
				        "required": true,
				        "timeoutMs": 3000,
				        "retryPolicy": {
				          "retryable": true,
				          "maxRetry": 1
				        },
				        "idempotencyKey": "7001:SAVE_REQUEST_MISSION",
				        "auditLogRequired": true
				      }
				    ],
				    "payload": {
				      "robotTaskPayload": null,
				      "requestRecordPayload": {
				        "taskType": "ROBOT_ACTION",
				        "intent": "DELIVER_OBJECT",
				        "missionType": "DELIVER_OBJECT",
				        "originalUtterance": "물 말고 주스",
				        "normalizedTargetObject": "주스",
				        "urgency": "NORMAL",
				        "patientId": 101,
				        "sessionId": 3001,
				        "requestId": 7001,
				        "metadata": {}
				      },
				      "staffPayload": null,
				      "nurseCallPayload": null,
				      "systemControlPayload": null
				    },
				    "loopMeta": {
				      "loopCount": 2,
				      "usedTools": [],
				      "finalReason": "request mission 저장 payload 생성 완료",
				      "elapsedMs": 2130
				    },
				    "error": null
				  },
				  "error": null
				}
				""", MediaType.APPLICATION_JSON));

		AgentPlanResponse response = agentPlanClient.call(createRequest());

		assertThat(response.success()).isTrue();
		assertThat(response.data().requestId()).isEqualTo(7001L);
		assertThat(response.data().agentState()).isEqualTo(AgentState.SUCCESS);
		assertThat(response.data().taskType().name()).isEqualTo("ROBOT_ACTION");
		assertThat(response.data().actionPlan()).hasSize(1);
		assertThat(response.data().actionPlan().get(0).actionType()).isEqualTo(ActionType.SAVE_REQUEST_MISSION);
		assertThat(response.data().payload().requestRecordPayload().normalizedTargetObject()).isEqualTo("주스");
		server.verify();
	}

	@Test
	@DisplayName("Agent Plan urgency LOW response is handled as NORMAL")
	void call_lowUrgencyMapsToNormal() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/plan"))
			.andRespond(withSuccess("""
				{
				  "success": true,
				  "data": {
				    "requestId": 7001,
				    "sessionId": 3001,
				    "patientId": 101,
				    "agentState": "SUCCESS",
				    "taskType": "ROBOT_ACTION",
				    "intent": "DELIVER_OBJECT",
				    "intentConfidence": 0.94,
				    "urgency": "LOW",
				    "problemDefinition": "환자가 주스를 요청했다.",
				    "replaceActiveRobotMission": false,
				    "requiresConfirmation": false,
				    "confirmationQuestion": null,
				    "responseText": "주스를 가져다드릴게요.",
				    "actionPlan": [
				      {
				        "actionId": "ACT-001",
				        "actionType": "SAVE_REQUEST_MISSION",
				        "actionCategory": "SAVE",
				        "executionMode": "SYNC",
				        "payloadRef": "requestRecordPayload",
				        "required": true,
				        "timeoutMs": 3000,
				        "retryPolicy": {
				          "retryable": true,
				          "maxRetry": 1
				        },
				        "idempotencyKey": "7001:SAVE_REQUEST_MISSION",
				        "auditLogRequired": true
				      }
				    ],
				    "payload": {
				      "robotTaskPayload": null,
				      "requestRecordPayload": {
				        "taskType": "ROBOT_ACTION",
				        "intent": "DELIVER_OBJECT",
				        "missionType": "DELIVER_OBJECT",
				        "originalUtterance": "주스",
				        "normalizedTargetObject": "주스",
				        "urgency": "LOW",
				        "patientId": 101,
				        "sessionId": 3001,
				        "requestId": 7001,
				        "metadata": {}
				      },
				      "staffPayload": null,
				      "nurseCallPayload": null,
				      "systemControlPayload": null
				    },
				    "loopMeta": {
				      "loopCount": 1,
				      "usedTools": [],
				      "finalReason": "SUCCESS",
				      "elapsedMs": 100
				    },
				    "error": null
				  },
				  "error": null
				}
				""", MediaType.APPLICATION_JSON));

		AgentPlanResponse response = agentPlanClient.call(createRequest());

		assertThat(response.data().urgency()).isEqualTo(Urgency.NORMAL);
		assertThat(response.data().payload().requestRecordPayload().urgency()).isEqualTo(Urgency.NORMAL);
		server.verify();
	}

	@Test
	@DisplayName("Unknown urgency except LOW remains INVALID_RESPONSE")
	void call_unknownUrgencyRemainsInvalidResponse() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/plan"))
			.andRespond(withSuccess("""
				{
				  "success": true,
				  "data": {
				    "requestId": 7001,
				    "sessionId": 3001,
				    "patientId": 101,
				    "agentState": "SUCCESS",
				    "taskType": "ROBOT_ACTION",
				    "intent": "DELIVER_OBJECT",
				    "intentConfidence": 0.94,
				    "urgency": "URGENT",
				    "problemDefinition": "환자가 주스를 요청했다.",
				    "replaceActiveRobotMission": false,
				    "requiresConfirmation": false,
				    "confirmationQuestion": null,
				    "responseText": "주스를 가져다드릴게요.",
				    "actionPlan": [],
				    "payload": {
				      "robotTaskPayload": null,
				      "requestRecordPayload": null,
				      "staffPayload": null,
				      "nurseCallPayload": null,
				      "systemControlPayload": null
				    },
				    "loopMeta": {
				      "loopCount": 1,
				      "usedTools": [],
				      "finalReason": "SUCCESS",
				      "elapsedMs": 100
				    },
				    "error": null
				  },
				  "error": null
				}
				""", MediaType.APPLICATION_JSON));

		assertThatThrownBy(() -> agentPlanClient.call(createRequest()))
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.INVALID_RESPONSE));
		server.verify();
	}

	@Test
	@DisplayName("401 응답은 내부 토큰 오류 예외로 변환한다")
	void call_invalidInternalToken() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/plan"))
			.andRespond(withStatus(HttpStatus.UNAUTHORIZED));

		assertThatThrownBy(() -> agentPlanClient.call(createRequest()))
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.INVALID_INTERNAL_TOKEN));
		server.verify();
	}

	@Test
	@DisplayName("Agent 4xx 응답은 요청 오류 예외로 변환한다")
	void call_agentClientError() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/plan"))
			.andRespond(withStatus(HttpStatus.UNPROCESSABLE_ENTITY));

		assertThatThrownBy(() -> agentPlanClient.call(createRequest()))
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.PLAN_REQUEST_FAILED));
		server.verify();
	}

	@Test
	@DisplayName("Agent 5xx 응답은 Agent 장애 예외로 변환한다")
	void call_agentServerError() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/plan"))
			.andRespond(withServerError());

		assertThatThrownBy(() -> agentPlanClient.call(createRequest()))
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.AGENT_UNAVAILABLE));
		server.verify();
	}

	@Test
	@DisplayName("504 응답은 Agent timeout 예외로 변환한다")
	void call_agentTimeout() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/plan"))
			.andRespond(withStatus(HttpStatus.GATEWAY_TIMEOUT));

		assertThatThrownBy(() -> agentPlanClient.call(createRequest()))
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.AGENT_TIMEOUT));
		server.verify();
	}

	@Test
	@DisplayName("응답 스키마가 올바르지 않으면 INVALID_RESPONSE 예외가 발생한다")
	void call_invalidResponse() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/plan"))
			.andRespond(withSuccess("""
				{
				  "success": true,
				  "data": {
				    "requestId": 7001,
				    "sessionId": 3001,
				    "patientId": 101,
				    "agentState": "SUCCESS",
				    "taskType": "ROBOT_ACTION"
				  },
				  "error": null
				}
				""", MediaType.APPLICATION_JSON));

		assertThatThrownBy(() -> agentPlanClient.call(createRequest()))
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.INVALID_RESPONSE));
		server.verify();
	}

	@Test
	@DisplayName("알 수 없는 actionType이면 INVALID_RESPONSE 예외가 발생한다")
	void call_unknownActionType() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/plan"))
			.andRespond(withSuccess("""
				{
				  "success": true,
				  "data": {
				    "requestId": 7001,
				    "sessionId": 3001,
				    "patientId": 101,
				    "agentState": "SUCCESS",
				    "taskType": "ROBOT_ACTION",
				    "intent": "DELIVER_OBJECT",
				    "intentConfidence": 0.94,
				    "urgency": "NORMAL",
				    "problemDefinition": "환자가 주스를 요청했다.",
				    "replaceActiveRobotMission": false,
				    "requiresConfirmation": false,
				    "confirmationQuestion": null,
				    "responseText": "주스를 가져다드릴게요.",
				    "actionPlan": [
				      {
				        "actionId": "ACT-001",
				        "actionType": "UNKNOWN_ACTION",
				        "actionCategory": "SAVE",
				        "executionMode": "SYNC",
				        "payloadRef": "requestRecordPayload",
				        "required": true,
				        "timeoutMs": 3000,
				        "retryPolicy": {
				          "retryable": true,
				          "maxRetry": 1
				        },
				        "idempotencyKey": "7001:UNKNOWN_ACTION",
				        "auditLogRequired": true
				      }
				    ],
				    "payload": {
				      "requestRecordPayload": {}
				    },
				    "loopMeta": {
				      "loopCount": 1,
				      "usedTools": [],
				      "finalReason": "테스트"
				    }
				  },
				  "error": null
				}
				""", MediaType.APPLICATION_JSON));

		assertThatThrownBy(() -> agentPlanClient.call(createRequest()))
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.INVALID_RESPONSE));
		server.verify();
	}

	@Test
	@DisplayName("actionPlan payloadRef가 가리키는 payload가 없으면 INVALID_RESPONSE 예외가 발생한다")
	void call_missingPayloadRefTarget() {
		server.expect(once(), requestTo("http://agent.test/internal/api/v1/agent/plan"))
			.andRespond(withSuccess("""
				{
				  "success": true,
				  "data": {
				    "requestId": 7001,
				    "sessionId": 3001,
				    "patientId": 101,
				    "agentState": "SUCCESS",
				    "taskType": "ROBOT_ACTION",
				    "intent": "DELIVER_OBJECT",
				    "intentConfidence": 0.94,
				    "urgency": "NORMAL",
				    "problemDefinition": "환자가 주스를 요청했다.",
				    "replaceActiveRobotMission": false,
				    "requiresConfirmation": false,
				    "confirmationQuestion": null,
				    "responseText": "주스를 가져다드릴게요.",
				    "actionPlan": [
				      {
				        "actionId": "ACT-001",
				        "actionType": "SAVE_REQUEST_MISSION",
				        "actionCategory": "SAVE",
				        "executionMode": "SYNC",
				        "payloadRef": "requestRecordPayload",
				        "required": true,
				        "timeoutMs": 3000,
				        "retryPolicy": {
				          "retryable": true,
				          "maxRetry": 1
				        },
				        "idempotencyKey": "7001:SAVE_REQUEST_MISSION",
				        "auditLogRequired": true
				      }
				    ],
				    "payload": {
				      "robotTaskPayload": null,
				      "requestRecordPayload": null,
				      "staffPayload": null,
				      "nurseCallPayload": null,
				      "systemControlPayload": null
				    },
				    "loopMeta": {
				      "loopCount": 1,
				      "usedTools": [],
				      "finalReason": "테스트"
				    }
				  },
				  "error": null
				}
				""", MediaType.APPLICATION_JSON));

		assertThatThrownBy(() -> agentPlanClient.call(createRequest()))
			.isInstanceOf(AgentClientException.class)
			.satisfies(ex -> assertThat(((AgentClientException)ex).getFailureType())
				.isEqualTo(AgentClientFailureType.INVALID_RESPONSE));
		server.verify();
	}

	private AgentPlanRequest createRequest() {
		return new AgentPlanRequest(
			7001L,
			"request-7001",
			3001L,
			"TAB-05",
			101L,
			"VOICE",
			"물 말고 주스",
			"JUICE",
			new AgentPlanRequest.AgentPlanMetadata(
				12L,
				"501",
				"A",
				"DEVICE-001",
				java.time.OffsetDateTime.parse("2026-05-06T12:30:00+09:00")
			)
		);
	}
}
