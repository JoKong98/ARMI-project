package com.armi.project.agent.client;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

import com.armi.project.agent.config.AgentProperties;
import com.armi.project.agent.dto.request.AgentSessionMemoryRequest;
import com.armi.project.common.security.internalapi.InternalApiConstants;

import lombok.extern.slf4j.Slf4j;

@Component
@Slf4j
public class AgentSessionMemoryClient {

	private final RestClient restClient;
	private final String memoryPath;

	public AgentSessionMemoryClient(AgentProperties agentProperties, RestClient.Builder restClientBuilder) {
		validateProperties(agentProperties);
		this.memoryPath = agentProperties.memoryPath();
		RestClient.Builder builder = restClientBuilder.baseUrl(agentProperties.memoryBaseUrl());
		builder.defaultHeader(InternalApiConstants.HEADER_NAME, agentProperties.outboundToken());
		if (agentProperties.connectTimeout() != null && agentProperties.readTimeout() != null) {
			SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
			requestFactory.setConnectTimeout(agentProperties.connectTimeout());
			requestFactory.setReadTimeout(agentProperties.readTimeout());
			builder.requestFactory(requestFactory);
		}

		this.restClient = builder.build();
	}

	public boolean requestMemoryExtraction(AgentSessionMemoryRequest request) {
		try {
			restClient.post()
				.uri(memoryPath)
				.contentType(MediaType.APPLICATION_JSON)
				.header(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
				.body(request)
				.retrieve()
				.toBodilessEntity();
			return true;
		} catch (RestClientException e) {
			log.warn(
				"Agent session memory request failed. sessionId={}, messageCount={}",
				request.sessionId(),
				request.messages() == null ? 0 : request.messages().size(),
				e
			);
			return false;
		}
	}

	private void validateProperties(AgentProperties agentProperties) {
		if (agentProperties.memoryBaseUrl() == null || agentProperties.memoryBaseUrl().isBlank()) {
			throw new IllegalStateException("Agent memoryBaseUrl is required.");
		}
		if (agentProperties.outboundToken() == null || agentProperties.outboundToken().isBlank()) {
			throw new IllegalStateException("Agent outboundToken is required.");
		}
	}
}
