package com.armi.project.common.exception;

import lombok.Getter;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;

@Getter
@RequiredArgsConstructor
public enum AuthErrorCode implements ErrorCode {

	INVALID_TABLET_SETUP_PASSWORD(HttpStatus.UNAUTHORIZED, "AUTH_401_TABLET_SETUP_PW", "태블릿 세팅 비밀번호가 올바르지 않습니다."),
	TOKEN_ISSUE_FAILED(HttpStatus.INTERNAL_SERVER_ERROR, "AUTH_500_TOKEN_ISSUE", "토큰 발급에 실패했습니다."),
	INVALID_TOKEN(HttpStatus.UNAUTHORIZED, "AUTH_401_INVALID_TOKEN", "유효하지 않은 토큰입니다.");

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
