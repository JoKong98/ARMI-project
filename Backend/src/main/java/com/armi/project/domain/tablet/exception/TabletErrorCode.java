package com.armi.project.domain.tablet.exception;

import com.armi.project.common.exception.ErrorCode;
import lombok.Getter;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;

@Getter
@RequiredArgsConstructor
public enum TabletErrorCode implements ErrorCode {

	TABLET_NOT_FOUND(HttpStatus.NOT_FOUND, "TABLET_404", "등록되지 않은 태블릿입니다."),
	INACTIVE_TABLET(HttpStatus.BAD_REQUEST, "TABLET_400_INACTIVE", "사용할 수 없는 태블릿입니다.");

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
