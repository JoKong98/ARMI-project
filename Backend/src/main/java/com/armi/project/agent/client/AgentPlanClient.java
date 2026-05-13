package com.armi.project.agent.client;

import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.util.Objects;
import java.util.concurrent.TimeUnit;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

import com.armi.project.agent.config.AgentProperties;
import com.armi.project.agent.dto.request.AgentPlanRequest;
import com.armi.project.agent.dto.response.AgentPlanResponse;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.agent.logging.AgentAuditLogger;
import com.armi.project.common.monitoring.AgentMetricsRecorder;
import com.armi.project.common.security.internalapi.InternalApiConstants;

import lombok.extern.slf4j.Slf4j;

@Component
@Slf4j
public class AgentPlanClient {

	private static final String PLAN_PATH = "/internal/api/v1/agent/plan";
	private static final String OPERATION = "plan";

	private final RestClient restClient;
	private final AgentMetricsRecorder metricsRecorder;
	private final AgentAuditLogger auditLogger;

	public AgentPlanClient(
		AgentProperties agentProperties,
		RestClient.Builder restClientBuilder,
		AgentMetricsRecorder metricsRecorder,
		AgentAuditLogger auditLogger
	) {
		validateProperties(agentProperties);
		RestClient.Builder builder = restClientBuilder.baseUrl(agentProperties.baseUrl());
		builder.defaultHeader(InternalApiConstants.HEADER_NAME, agentProperties.outboundToken());
		if (agentProperties.connectTimeout() != null && agentProperties.readTimeout() != null) {
			SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
			requestFactory.setConnectTimeout(agentProperties.connectTimeout());
			requestFactory.setReadTimeout(agentProperties.readTimeout());
			builder.requestFactory(requestFactory);
		}

		this.restClient = builder.build();
		this.metricsRecorder = metricsRecorder;
		this.auditLogger = auditLogger;
	}

	public AgentPlanResponse call(AgentPlanRequest request) {
		long startNanos = System.nanoTime();
		metricsRecorder.recordRequest(OPERATION);
		auditLogger.logPlanRequest(request);
		try {
			AgentPlanResponse response = restClient.post()
				.uri(PLAN_PATH)
				.contentType(MediaType.APPLICATION_JSON)
				.header(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
				.body(request)
				.retrieve()
				.onStatus(status -> status.value() == 401, (httpRequest, clientResponse) -> {
					throw new AgentClientException(
						AgentClientFailureType.INVALID_INTERNAL_TOKEN,
						clientResponse.getStatusCode(),
						"Agent 내부 인증 토큰이 유효하지 않습니다.",
						null
					);
				})
				.onStatus(status -> status.value() == 504, (httpRequest, clientResponse) -> {
					throw new AgentClientException(
						AgentClientFailureType.AGENT_TIMEOUT,
						clientResponse.getStatusCode(),
						"Agent Plan 호출 시간이 초과되었습니다.",
						null
					);
				})
				.onStatus(status -> status.is4xxClientError(), (httpRequest, clientResponse) -> {
					throw new AgentClientException(
						AgentClientFailureType.PLAN_REQUEST_FAILED,
						clientResponse.getStatusCode(),
						"Agent Plan 요청이 거부되었습니다.",
						null
					);
				})
				.onStatus(HttpStatusCode::is5xxServerError, (httpRequest, clientResponse) -> {
					throw new AgentClientException(
						AgentClientFailureType.AGENT_UNAVAILABLE,
						clientResponse.getStatusCode(),
						"Agent Plan 처리 중 Agent 장애가 발생했습니다.",
						null
					);
				})
				.body(AgentPlanResponse.class);

			validateResponse(response);
			long elapsedNanos = System.nanoTime() - startNanos;
			metricsRecorder.recordSuccess(OPERATION);
			metricsRecorder.recordLatency(OPERATION, elapsedNanos);
			auditLogger.logPlanResponse(response, TimeUnit.NANOSECONDS.toMillis(elapsedNanos));
			return response;
		} catch (ResourceAccessException e) {
			AgentClientException exception = handleResourceAccessFailure(e);
			recordFailure(request, exception, startNanos);
			throw exception;
		} catch (AgentClientException e) {
			recordFailure(request, e, startNanos);
			throw e;
		} catch (RestClientException e) {
			AgentClientException exception = new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"Agent Plan 응답을 해석할 수 없습니다.",
				e
			);
			recordFailure(request, exception, startNanos);
			throw exception;
		}
	}

	private void recordFailure(AgentPlanRequest request, AgentClientException exception, long startNanos) {
		long elapsedNanos = System.nanoTime() - startNanos;
		AgentClientFailureType failureType = exception.getFailureType();
		metricsRecorder.recordError(OPERATION, failureType);
		if (failureType == AgentClientFailureType.AGENT_TIMEOUT) {
			metricsRecorder.recordTimeout(OPERATION);
		}
		metricsRecorder.recordLatency(OPERATION, elapsedNanos);
		auditLogger.logPlanFailure(
			request,
			failureType == null ? "UNKNOWN" : failureType.name(),
			TimeUnit.NANOSECONDS.toMillis(elapsedNanos)
		);
	}

	private void validateProperties(AgentProperties agentProperties) {
		if (agentProperties.baseUrl() == null || agentProperties.baseUrl().isBlank()) {
			throw new AgentClientException(
				AgentClientFailureType.AGENT_UNAVAILABLE,
				"Agent baseUrl 설정이 필요합니다."
			);
		}
		if (agentProperties.outboundToken() == null || agentProperties.outboundToken().isBlank()) {
			throw new AgentClientException(
				AgentClientFailureType.INVALID_INTERNAL_TOKEN,
				"Agent 내부 인증 토큰 설정이 필요합니다."
			);
		}
	}

	private void validateResponse(AgentPlanResponse response) {
		if (response == null || response.data() == null) {
			throw new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"Agent Plan 응답 스키마가 올바르지 않습니다."
			);
		}
		validateRequired(response.data().requestId(), "requestId");
		validateRequired(response.data().sessionId(), "sessionId");
		validateRequired(response.data().patientId(), "patientId");
		validateRequired(response.data().agentState(), "agentState");
		validateRequired(response.data().taskType(), "taskType");
		validateRequired(response.data().intent(), "intent");
		validateRequired(response.data().intentConfidence(), "intentConfidence");
		validateRequired(response.data().urgency(), "urgency");
		validateRequired(response.data().problemDefinition(), "problemDefinition");
		validateRequired(response.data().replaceActiveRobotMission(), "replaceActiveRobotMission");
		validateRequired(response.data().requiresConfirmation(), "requiresConfirmation");
		validateRequired(response.data().responseText(), "responseText");
		validateRequired(response.data().actionPlan(), "actionPlan");
		validateRequired(response.data().payload(), "payload");
		validateRequired(response.data().loopMeta(), "loopMeta");

		for (AgentPlanAction action : response.data().actionPlan()) {
			validateAction(action, response.data().payload());
		}
	}

	private void validateAction(
		AgentPlanAction action,
		AgentPlanResponse.AgentPlanPayload payload
	) {
		if (action == null) {
			throw new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"Agent Plan 응답 actionPlan 항목이 올바르지 않습니다."
			);
		}
		validateRequired(action.actionId(), "actionPlan.actionId");
		validateRequired(action.actionType(), "actionPlan.actionType");
		validateRequired(action.actionCategory(), "actionPlan.actionCategory");
		validateRequired(action.executionMode(), "actionPlan.executionMode");
		validateRequired(action.payloadRef(), "actionPlan.payloadRef");
		validateRequired(action.required(), "actionPlan.required");
		validateRequired(action.timeoutMs(), "actionPlan.timeoutMs");
		validateRequired(action.retryPolicy(), "actionPlan.retryPolicy");
		validateRequired(action.retryPolicy().retryable(), "actionPlan.retryPolicy.retryable");
		validateRequired(action.retryPolicy().maxRetry(), "actionPlan.retryPolicy.maxRetry");
		validateRequired(action.idempotencyKey(), "actionPlan.idempotencyKey");
		validateRequired(action.auditLogRequired(), "actionPlan.auditLogRequired");

		if (payload.getByRef(action.payloadRef()) == null) {
			throw new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"Agent Plan 응답 actionPlan의 payloadRef에 해당하는 payload가 없습니다."
			);
		}
	}

	private void validateRequired(Object value, String fieldName) {
		if (value == null || value instanceof String stringValue && stringValue.isBlank()) {
			throw new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"Agent Plan 응답에 " + fieldName + "가 없습니다."
			);
		}
	}

	private AgentClientException handleResourceAccessFailure(ResourceAccessException exception) {
		Throwable rootCause = getRootCause(exception);
		if (rootCause instanceof SocketTimeoutException) {
			return new AgentClientException(
				AgentClientFailureType.AGENT_TIMEOUT,
				"Agent Plan 호출 시간이 초과되었습니다.",
				exception
			);
		}
		if (rootCause instanceof ConnectException) {
			return new AgentClientException(
				AgentClientFailureType.CONNECTION_FAILED,
				"Agent 서버에 연결할 수 없습니다.",
				exception
			);
		}
		return new AgentClientException(
			AgentClientFailureType.AGENT_UNAVAILABLE,
			"Agent Plan 호출에 실패했습니다.",
			exception
		);
	}

	private Throwable getRootCause(Throwable throwable) {
		Throwable current = throwable;
		while (current.getCause() != null && !Objects.equals(current, current.getCause())) {
			current = current.getCause();
		}
		return current;
	}
}
