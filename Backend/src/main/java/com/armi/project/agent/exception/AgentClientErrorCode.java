package com.armi.project.agent.exception;

import org.springframework.http.HttpStatus;

import com.armi.project.common.exception.ErrorCode;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum AgentClientErrorCode implements ErrorCode {

	INVALID_INTERNAL_TOKEN(
		HttpStatus.BAD_GATEWAY,
		"AGENT_CLIENT_502_INVALID_INTERNAL_TOKEN",
		"Agent 내부 인증 토큰이 유효하지 않습니다."
	),
	PLAN_REQUEST_FAILED(
		HttpStatus.BAD_GATEWAY,
		"AGENT_CLIENT_502_PLAN_REQUEST_FAILED",
		"Agent Plan 요청이 거부되었습니다."
	),
	INVALID_RESPONSE(
		HttpStatus.BAD_GATEWAY,
		"AGENT_CLIENT_502_INVALID_RESPONSE",
		"Agent 응답 스키마가 올바르지 않습니다."
	),
	AGENT_UNAVAILABLE(
		HttpStatus.SERVICE_UNAVAILABLE,
		"AGENT_CLIENT_503_UNAVAILABLE",
		"Agent 서비스를 사용할 수 없습니다."
	),
	AGENT_TIMEOUT(
		HttpStatus.SERVICE_UNAVAILABLE,
		"AGENT_CLIENT_503_TIMEOUT",
		"Agent 호출 시간이 초과되었습니다."
	),
	CONNECTION_FAILED(
		HttpStatus.SERVICE_UNAVAILABLE,
		"AGENT_CLIENT_503_CONNECTION_FAILED",
		"Agent 서버에 연결할 수 없습니다."
	),
	HEALTH_CHECK_FAILED(
		HttpStatus.SERVICE_UNAVAILABLE,
		"AGENT_CLIENT_503_HEALTH_CHECK_FAILED",
		"Agent 상태 확인에 실패했습니다."
	);

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;

	public static AgentClientErrorCode from(AgentClientFailureType failureType) {
		return switch (failureType) {
			case INVALID_INTERNAL_TOKEN -> INVALID_INTERNAL_TOKEN;
			case PLAN_REQUEST_FAILED -> PLAN_REQUEST_FAILED;
			case INVALID_RESPONSE -> INVALID_RESPONSE;
			case AGENT_UNAVAILABLE -> AGENT_UNAVAILABLE;
			case AGENT_TIMEOUT -> AGENT_TIMEOUT;
			case CONNECTION_FAILED -> CONNECTION_FAILED;
			case HEALTH_CHECK_FAILED -> HEALTH_CHECK_FAILED;
		};
	}
}
