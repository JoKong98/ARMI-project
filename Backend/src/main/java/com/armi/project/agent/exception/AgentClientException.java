package com.armi.project.agent.exception;

import org.springframework.http.HttpStatusCode;

import lombok.Getter;

@Getter
public class AgentClientException extends RuntimeException {

	private final AgentClientFailureType failureType;
	private final HttpStatusCode httpStatusCode;

	public AgentClientException(AgentClientFailureType failureType, String message) {
		this(failureType, null, message, null);
	}

	public AgentClientException(AgentClientFailureType failureType, String message, Throwable cause) {
		this(failureType, null, message, cause);
	}

	public AgentClientException(
		AgentClientFailureType failureType,
		HttpStatusCode httpStatusCode,
		String message,
		Throwable cause
	) {
		super(message, cause);
		this.failureType = failureType;
		this.httpStatusCode = httpStatusCode;
	}
}
