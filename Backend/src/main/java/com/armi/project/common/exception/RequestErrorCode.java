package com.armi.project.common.exception;

import org.springframework.http.HttpStatus;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum RequestErrorCode implements ErrorCode {

	INVALID_STATUS_TRANSITION(HttpStatus.BAD_REQUEST, "REQUEST_400_STATE", "허용되지 않은 요청 상태 전이입니다."),
	ACTIVE_CONVERSATION_CONFLICT(
		HttpStatus.CONFLICT,
		"ACTIVE_CONVERSATION_CONFLICT",
		"이전 대화 요청을 처리 중입니다."
	),
	ACTIVE_DELIVERY_MISSION_CONFLICT(
		HttpStatus.CONFLICT,
		"ACTIVE_DELIVERY_MISSION_CONFLICT",
		"진행 중인 물품 전달 작업이 있습니다."
	),
	REQUEST_ALREADY_IN_PROGRESS(HttpStatus.CONFLICT, "REQUEST_409_ALREADY_IN_PROGRESS", "현재 태블릿에 처리 중인 요청이 있습니다."),
	MISSION_ALREADY_IN_PROGRESS(HttpStatus.CONFLICT, "MISSION_409_ALREADY_IN_PROGRESS", "현재 태블릿에 진행 중인 Mission이 있습니다."),
	ACTIVE_MISSION_NOT_FOUND(HttpStatus.NOT_FOUND, "MISSION_404_ACTIVE_NOT_FOUND", "현재 수행 중인 Mission이 없습니다."),
	CONTROL_PC_REQUEST_FAILED(HttpStatus.SERVICE_UNAVAILABLE, "CONTROL_PC_503_REQUEST_FAILED", "Control PC 요청 처리에 실패했습니다."),
	ROBOT_ID_NOT_FOUND(HttpStatus.NOT_FOUND, "ROBOT_404_NOT_FOUND", "태블릿에 연결된 로봇을 찾을 수 없습니다.");

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
