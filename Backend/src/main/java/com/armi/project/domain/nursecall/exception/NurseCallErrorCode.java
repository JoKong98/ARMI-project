package com.armi.project.domain.nursecall.exception;

import org.springframework.http.HttpStatus;

import com.armi.project.common.exception.ErrorCode;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum NurseCallErrorCode implements ErrorCode {

	INVALID_STATUS(HttpStatus.BAD_REQUEST, "NURSE_CALL_400_INVALID_STATUS", "올바르지 않은 호출 상태입니다."),
	INVALID_PRIORITY(HttpStatus.BAD_REQUEST, "NURSE_CALL_400_INVALID_PRIORITY", "올바르지 않은 호출 우선순위입니다."),
	INVALID_REQUEST(HttpStatus.BAD_REQUEST, "NURSE_CALL_400_INVALID_REQUEST", "요청 형식이 올바르지 않습니다."),
	SESSION_NOT_FOUND(HttpStatus.NOT_FOUND, "NURSE_CALL_404_SESSION_NOT_FOUND", "활성 세션이 존재하지 않습니다."),
	MISSION_NOT_FOUND(HttpStatus.NOT_FOUND, "NURSE_CALL_404_MISSION_NOT_FOUND", "Mission을 찾을 수 없습니다."),
	NOT_FOUND(HttpStatus.NOT_FOUND, "NURSE_CALL_404_NOT_FOUND", "존재하지 않는 호출입니다."),
	ACTIVE_EMERGENCY_NURSE_CALL_CONFLICT(
		HttpStatus.CONFLICT,
		"ACTIVE_EMERGENCY_NURSE_CALL_CONFLICT",
		"진행 중인 긴급 간호사 호출이 있습니다."
	),
	ALREADY_ACTIVE(HttpStatus.CONFLICT, "NURSE_CALL_409_ALREADY_ACTIVE", "이미 진행 중인 호출이 존재합니다."),
	ALREADY_RESOLVED(HttpStatus.CONFLICT, "NURSE_CALL_409_ALREADY_RESOLVED", "이미 완료된 호출입니다."),
	INVALID_STATUS_TRANSITION(
		HttpStatus.CONFLICT,
		"NURSE_CALL_409_INVALID_STATUS_TRANSITION",
		"허용되지 않는 상태 변경입니다."
	);

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
