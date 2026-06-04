package com.armi.project.agent.client;

import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.util.Objects;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

import com.armi.project.agent.config.AgentProperties;
import com.armi.project.agent.dto.response.AgentHealthResponse;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.common.monitoring.AgentMetricsRecorder;
import com.armi.project.common.security.internalapi.InternalApiConstants;

import lombok.extern.slf4j.Slf4j;

@Component
@Slf4j
public class AgentHealthClient {

	private static final String HEALTH_PATH = "/internal/api/v1/agent/health";
	private static final String READY_STATUS = "READY";
	private static final String OPERATION = "health";

	private final RestClient restClient;
	private final AgentMetricsRecorder metricsRecorder;

	public AgentHealthClient(
		AgentProperties agentProperties,
		RestClient.Builder restClientBuilder,
		AgentMetricsRecorder metricsRecorder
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
	}

	private void validateProperties(AgentProperties agentProperties) {
		if (agentProperties.baseUrl() == null || agentProperties.baseUrl().isBlank()) {
			throw new AgentClientException(
				AgentClientFailureType.HEALTH_CHECK_FAILED,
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

	public AgentHealthResponse checkAgentHealth() {
		long startNanos = System.nanoTime();
		metricsRecorder.recordRequest(OPERATION);
		try {
			AgentHealthResponse response = restClient.get()
				.uri(HEALTH_PATH)
				.header(HttpHeaders.ACCEPT, "application/json")
				.retrieve()
				.onStatus(status -> status.value() == 401, (request, clientResponse) -> {
					throw new AgentClientException(
						AgentClientFailureType.INVALID_INTERNAL_TOKEN,
						clientResponse.getStatusCode(),
						"Agent 내부 인증 토큰이 유효하지 않습니다.",
						null
					);
				})
				.onStatus(status -> status.value() == 503, (request, clientResponse) -> {
				})
				.onStatus(HttpStatusCode::isError, (request, clientResponse) -> {
					throw new AgentClientException(
						AgentClientFailureType.HEALTH_CHECK_FAILED,
						clientResponse.getStatusCode(),
						"Agent 상태 확인 중 오류가 발생했습니다.",
						null
					);
				})
				.body(AgentHealthResponse.class);

			if (response == null || response.data() == null) {
				throw new AgentClientException(
					AgentClientFailureType.INVALID_RESPONSE,
					"Agent Health 응답 스키마가 올바르지 않습니다."
				);
			}
			logHealthResult(response);
			metricsRecorder.recordSuccess(OPERATION);
			metricsRecorder.recordLatency(OPERATION, System.nanoTime() - startNanos);
			return response;
		} catch (ResourceAccessException e) {
			AgentClientException exception = handleResourceAccessFailure(e);
			recordFailure(exception, startNanos);
			log.warn("Agent health check failed. failureType={}, message={}", exception.getFailureType(), exception.getMessage());
			throw exception;
		} catch (AgentClientException e) {
			recordFailure(e, startNanos);
			log.warn("Agent health check failed. failureType={}, message={}", e.getFailureType(), e.getMessage());
			throw e;
		} catch (RestClientException e) {
			log.warn("Agent health response parsing failed. message={}", e.getMessage());
			AgentClientException exception = new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"Agent Health 응답을 해석할 수 없습니다.",
				e
			);
			recordFailure(exception, startNanos);
			throw exception;
		}
	}

	private void recordFailure(AgentClientException exception, long startNanos) {
		AgentClientFailureType failureType = exception.getFailureType();
		metricsRecorder.recordError(OPERATION, failureType);
		if (failureType == AgentClientFailureType.AGENT_TIMEOUT) {
			metricsRecorder.recordTimeout(OPERATION);
		}
		metricsRecorder.recordLatency(OPERATION, System.nanoTime() - startNanos);
	}

	public boolean isAgentReady() {
		try {
			return isAgentReady(checkAgentHealth());
		} catch (AgentClientException e) {
			return false;
		}
	}

	public boolean isAgentReady(AgentHealthResponse response) {
		if (response == null || response.data() == null) {
			return false;
		}
		return response.success()
			&& response.data().ready()
			&& READY_STATUS.equals(response.data().agentStatus());
	}

	private void logHealthResult(AgentHealthResponse response) {
		AgentHealthResponse.AgentHealthData data = response.data();
		if (isAgentReady(response)) {
			log.info(
				"Agent health checked. status={}, ready={}, modelStatus={}, toolClientStatus={}, schemaStatus={}",
				data.agentStatus(),
				data.ready(),
				data.modelStatus(),
				data.toolClientStatus(),
				data.schemaStatus()
			);
			return;
		}
		log.warn(
			"Agent health checked but not ready. success={}, status={}, ready={}, modelStatus={}, toolClientStatus={}, schemaStatus={}, errorCode={}",
			response.success(),
			data.agentStatus(),
			data.ready(),
			data.modelStatus(),
			data.toolClientStatus(),
			data.schemaStatus(),
			response.error() == null ? null : response.error().code()
		);
	}

	private AgentClientException handleResourceAccessFailure(ResourceAccessException exception) {
		Throwable rootCause = getRootCause(exception);
		if (rootCause instanceof SocketTimeoutException) {
			return new AgentClientException(
				AgentClientFailureType.AGENT_TIMEOUT,
				"Agent Health 호출 시간이 초과되었습니다.",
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
			AgentClientFailureType.HEALTH_CHECK_FAILED,
			"Agent Health 호출에 실패했습니다.",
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
