package com.armi.project.common.exception;

import lombok.Getter;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;

@Getter
@RequiredArgsConstructor
public enum RequestErrorCode implements ErrorCode {

	INVALID_STATUS_TRANSITION(HttpStatus.BAD_REQUEST, "REQUEST_400_STATE", "허용되지 않은 요청 상태 전이입니다."),
	REQUEST_ALREADY_IN_PROGRESS(HttpStatus.CONFLICT, "REQUEST_409_ALREADY_IN_PROGRESS", "현재 태블릿에 처리 중인 요청이 있습니다."),
	MISSION_ALREADY_IN_PROGRESS(HttpStatus.CONFLICT, "MISSION_409_ALREADY_IN_PROGRESS", "현재 태블릿에 진행 중인 Mission이 있습니다.");

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
