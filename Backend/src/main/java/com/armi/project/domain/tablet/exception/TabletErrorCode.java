package com.armi.project.domain.tablet.exception;

import com.armi.project.common.exception.ErrorCode;
import lombok.Getter;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;

@Getter
@RequiredArgsConstructor
public enum TabletErrorCode implements ErrorCode {

	TABLET_NOT_FOUND(HttpStatus.NOT_FOUND, "TABLET_404", "등록되지 않은 태블릿입니다."),
	INACTIVE_TABLET(HttpStatus.BAD_REQUEST, "TABLET_400_INACTIVE", "사용할 수 없는 태블릿입니다."),
	TABLET_ACCESS_DENIED(HttpStatus.FORBIDDEN, "TABLET_403_ACCESS_DENIED", "요청 태블릿과 인증 토큰의 태블릿 정보가 일치하지 않습니다.");

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
