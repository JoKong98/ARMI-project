package com.armi.project.domain.staff.exception;

import org.springframework.http.HttpStatus;

import com.armi.project.common.exception.ErrorCode;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum StaffErrorCode implements ErrorCode {

	STAFF_ACCESS_DENIED(HttpStatus.FORBIDDEN, "STAFF_403_ACCESS_DENIED", "의료진 권한이 필요합니다."),
	INVALID_CREDENTIALS(HttpStatus.UNAUTHORIZED, "STAFF_AUTH_401_INVALID_CREDENTIALS", "아이디 또는 비밀번호가 올바르지 않습니다."),
	DISABLED(HttpStatus.FORBIDDEN, "STAFF_AUTH_403_DISABLED", "사용할 수 없는 계정입니다."),
	INVALID_REQUEST(HttpStatus.BAD_REQUEST, "STAFF_AUTH_400_INVALID_REQUEST", "로그인 요청값이 올바르지 않습니다.");

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
