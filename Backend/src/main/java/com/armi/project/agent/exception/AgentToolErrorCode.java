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
	),

	INVALID_OBJECT_POLICY_REQUEST(
		HttpStatus.BAD_REQUEST,
		"AGENT_TOOL_400_INVALID_OBJECT_POLICY_REQUEST",
		"물품 정책 조회 요청 형식이 올바르지 않습니다."
	),
	EMPTY_CANDIDATE_OBJECT(
		HttpStatus.BAD_REQUEST,
		"AGENT_TOOL_400_EMPTY_CANDIDATE_OBJECT",
		"후보 물품명이 비어 있습니다."
	),
	OBJECT_POLICY_ACCESS_DENIED(
		HttpStatus.FORBIDDEN,
		"AGENT_TOOL_403_OBJECT_POLICY_ACCESS_DENIED",
		"물품 정책 조회 권한이 없습니다."
	),
	OBJECT_POLICY_UNAVAILABLE(
		HttpStatus.SERVICE_UNAVAILABLE,
		"AGENT_TOOL_503_OBJECT_POLICY_UNAVAILABLE",
		"물품 정책을 조회할 수 없습니다."
	);

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
