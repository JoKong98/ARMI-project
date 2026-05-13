package com.armi.project.agent.logging;

import org.springframework.stereotype.Component;

import com.armi.project.agent.dto.request.AgentPlanRequest;
import com.armi.project.agent.dto.response.AgentPlanResponse;
import com.armi.project.common.logging.SensitiveLogMasker;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Component
@RequiredArgsConstructor
@Slf4j(topic = "com.armi.project.audit.agent")
public class AgentAuditLogger {

	private final ObjectMapper objectMapper;
	private final SensitiveLogMasker sensitiveLogMasker;

	public void logPlanRequest(AgentPlanRequest request) {
		if (!log.isDebugEnabled()) {
			return;
		}
		log.debug(
			"Agent plan request audit. requestId={}, sessionId={}, patientId={}, tabletId={}, payload={}",
			request == null ? null : request.requestId(),
			request == null ? null : request.sessionId(),
			request == null ? null : request.patientId(),
			request == null ? null : request.tabletId(),
			toMaskedJson(request)
		);
	}

	public void logPlanResponse(AgentPlanResponse response, long elapsedMs) {
		if (!log.isDebugEnabled()) {
			return;
		}
		AgentPlanResponse.AgentPlanData data = response == null ? null : response.data();
		log.debug(
			"Agent plan response audit. requestId={}, sessionId={}, patientId={}, agentState={}, taskType={}, intent={}, elapsedMs={}, payload={}",
			data == null ? null : data.requestId(),
			data == null ? null : data.sessionId(),
			data == null ? null : data.patientId(),
			data == null ? null : data.agentState(),
			data == null ? null : data.taskType(),
			data == null ? null : data.intent(),
			elapsedMs,
			toMaskedJson(response)
		);
	}

	public void logPlanFailure(AgentPlanRequest request, String errorCode, long elapsedMs) {
		log.warn(
			"Agent plan failed. requestId={}, sessionId={}, patientId={}, tabletId={}, errorCode={}, elapsedMs={}",
			request == null ? null : request.requestId(),
			request == null ? null : request.sessionId(),
			request == null ? null : request.patientId(),
			request == null ? null : request.tabletId(),
			errorCode,
			elapsedMs
		);
	}

	private String toMaskedJson(Object payload) {
		if (payload == null) {
			return null;
		}
		try {
			return sensitiveLogMasker.mask(objectMapper.writeValueAsString(payload));
		} catch (JsonProcessingException e) {
			return sensitiveLogMasker.mask(payload);
		}
	}
}
