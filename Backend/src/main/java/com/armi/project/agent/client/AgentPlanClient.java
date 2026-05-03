package com.armi.project.agent.client;

import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.util.Objects;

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
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.common.security.internalapi.InternalApiConstants;

@Component
public class AgentPlanClient {

	private static final String PLAN_PATH = "/internal/api/v1/agent/plan";

	private final RestClient restClient;

	public AgentPlanClient(AgentProperties agentProperties, RestClient.Builder restClientBuilder) {
		validateProperties(agentProperties);
		RestClient.Builder builder = restClientBuilder.baseUrl(agentProperties.baseUrl());
		builder.defaultHeader(InternalApiConstants.HEADER_NAME, agentProperties.internalToken());
		if (agentProperties.connectTimeout() != null && agentProperties.readTimeout() != null) {
			SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
			requestFactory.setConnectTimeout(agentProperties.connectTimeout());
			requestFactory.setReadTimeout(agentProperties.readTimeout());
			builder.requestFactory(requestFactory);
		}

		this.restClient = builder.build();
	}

	public AgentPlanResponse call(AgentPlanRequest request) {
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
			return response;
		} catch (ResourceAccessException e) {
			throw handleResourceAccessFailure(e);
		} catch (AgentClientException e) {
			throw e;
		} catch (RestClientException e) {
			throw new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"Agent Plan 응답을 해석할 수 없습니다.",
				e
			);
		}
	}

	private void validateProperties(AgentProperties agentProperties) {
		if (agentProperties.baseUrl() == null || agentProperties.baseUrl().isBlank()) {
			throw new AgentClientException(
				AgentClientFailureType.AGENT_UNAVAILABLE,
				"Agent baseUrl 설정이 필요합니다."
			);
		}
		if (agentProperties.internalToken() == null || agentProperties.internalToken().isBlank()) {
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
		if (response.data().agentState() == null || response.data().agentState().isBlank()) {
			throw new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"Agent Plan 응답에 agentState가 없습니다."
			);
		}
		if (response.data().taskType() == null || response.data().taskType().isBlank()) {
			throw new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"Agent Plan 응답에 taskType이 없습니다."
			);
		}
		if (response.data().actionPlan() == null) {
			throw new AgentClientException(
				AgentClientFailureType.INVALID_RESPONSE,
				"Agent Plan 응답에 actionPlan이 없습니다."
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
