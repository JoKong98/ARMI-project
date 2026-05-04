package com.armi.project.domain.session.exception;

import org.springframework.http.HttpStatus;

import com.armi.project.common.exception.ErrorCode;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum SessionErrorCode implements ErrorCode {

	SESSION_ACCESS_DENIED(HttpStatus.FORBIDDEN, "SESSION_403_ACCESS_DENIED", "세션 접근 권한이 없습니다."),
	SESSION_NOT_FOUND(HttpStatus.NOT_FOUND, "SESSION_404_NOT_FOUND", "세션을 찾을 수 없습니다."),
	CHAT_HISTORY_UNAVAILABLE(HttpStatus.SERVICE_UNAVAILABLE, "CHAT_503_HISTORY_UNAVAILABLE", "대화 이력을 조회할 수 없습니다.");

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
