package com.armi.project.agent.exception;

import org.springframework.http.HttpStatus;

import com.armi.project.common.exception.ErrorCode;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum AgentToolErrorCode implements ErrorCode {

	INVALID_CONTEXT_REQUEST(
		HttpStatus.BAD_REQUEST,
		"AGENT_TOOL_400_INVALID_CONTEXT_REQUEST",
		"문맥 조회 요청 형식이 올바르지 않습니다."
	),
	CONTEXT_ACCESS_DENIED(
		HttpStatus.FORBIDDEN,
		"AGENT_TOOL_403_CONTEXT_ACCESS_DENIED",
		"해당 세션 또는 환자 문맥에 접근할 수 없습니다."
	),
	CONTEXT_UNAVAILABLE(
		HttpStatus.SERVICE_UNAVAILABLE,
		"AGENT_TOOL_503_CONTEXT_UNAVAILABLE",
		"문맥 정보를 조회할 수 없습니다."
	);

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
