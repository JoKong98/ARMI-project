package com.armi.project.domain.mission.exception;

import org.springframework.http.HttpStatus;

import com.armi.project.common.exception.ErrorCode;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum MissionErrorCode implements ErrorCode {

	INVALID_STATUS_TRANSITION(HttpStatus.BAD_REQUEST, "MISSION_400_STATE", "허용되지 않은 미션 상태 전이입니다."),
	INVALID_CANCEL_STATUS(HttpStatus.BAD_REQUEST, "MISSION_400_INVALID_STATUS", "취소할 수 없는 미션 상태입니다."),
	MISSION_ACCESS_DENIED(HttpStatus.FORBIDDEN, "MISSION_403_ACCESS_DENIED", "미션 접근 권한이 없습니다."),
	MISSION_ALREADY_FINISHED(HttpStatus.CONFLICT, "MISSION_409_ALREADY_FINISHED", "이미 종료된 미션입니다."),
	MISSION_NOT_FOUND(HttpStatus.NOT_FOUND, "MISSION_404_NOT_FOUND", "미션을 찾을 수 없습니다."),
	MISSION_STATE_EXPIRED(HttpStatus.GONE, "MISSION_410_STATE_EXPIRED", "상태가 만료되었습니다."),
	MISSION_STATE_UNAVAILABLE(HttpStatus.SERVICE_UNAVAILABLE, "MISSION_503_STATE_UNAVAILABLE", "상태 조회 불가");

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
