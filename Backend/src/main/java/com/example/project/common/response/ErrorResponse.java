package com.example.project.common.response;

import com.example.project.common.exception.ErrorCode;
import lombok.Getter;

import java.time.LocalDateTime;
import java.util.List;

@Getter
public class ErrorResponse {

	private final int status;
	private final String code;
	private final String message;
	private final String path;
	private final LocalDateTime timestamp;
	private final List<FieldError> fieldErrors;

	private ErrorResponse(int status, String code, String message, String path, List<FieldError> fieldErrors) {
		this.status = status;
		this.code = code;
		this.message = message;
		this.path = path;
		this.timestamp = LocalDateTime.now();
		this.fieldErrors = fieldErrors;
	}

	public static ErrorResponse of(ErrorCode errorCode, String path) {
		return new ErrorResponse(
			errorCode.getHttpStatus().value(),
			errorCode.getCode(),
			errorCode.getMessage(),
			path,
			List.of()
		);
	}

	public static ErrorResponse of(ErrorCode errorCode, String path, List<FieldError> fieldErrors) {
		return new ErrorResponse(
			errorCode.getHttpStatus().value(),
			errorCode.getCode(),
			errorCode.getMessage(),
			path,
			fieldErrors
		);
	}

	public record FieldError(String field, String reason) {
	}
}
