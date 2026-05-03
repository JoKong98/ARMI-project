package com.armi.project.domain.nursecall.exception;

import org.springframework.http.HttpStatus;

import com.armi.project.common.exception.ErrorCode;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum NurseCallErrorCode implements ErrorCode {

	INVALID_PRIORITY(HttpStatus.BAD_REQUEST, "NURSE_CALL_400_INVALID_PRIORITY", "호출 우선순위가 올바르지 않습니다."),
	INVALID_REQUEST(HttpStatus.BAD_REQUEST, "NURSE_CALL_400_INVALID_REQUEST", "요청 형식이 올바르지 않습니다."),
	SESSION_NOT_FOUND(HttpStatus.NOT_FOUND, "NURSE_CALL_404_SESSION_NOT_FOUND", "활성 세션이 존재하지 않습니다."),
	MISSION_NOT_FOUND(HttpStatus.NOT_FOUND, "NURSE_CALL_404_MISSION_NOT_FOUND", "Mission을 찾을 수 없습니다."),
	ALREADY_ACTIVE(HttpStatus.CONFLICT, "NURSE_CALL_409_ALREADY_ACTIVE", "이미 진행 중인 호출이 존재합니다.");

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
