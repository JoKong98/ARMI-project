package com.armi.project.common.response;

import com.armi.project.common.exception.ErrorCode;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Getter;

import java.time.LocalDateTime;
import java.util.List;

@Getter
@Schema(description = "에러 응답")
public class ErrorResponse {

	@Schema(description = "HTTP 상태 코드", example = "401")
	private final int status;

	@Schema(description = "에러 코드", example = "AUTH_001")
	private final String code;

	@Schema(description = "에러 메시지", example = "인증 정보가 없거나 유효하지 않습니다.")
	private final String message;

	@Schema(description = "요청 경로", example = "/api/v1/tablets/TAB-001/requests")
	private final String path;

	@Schema(description = "에러 발생 시각")
	private final LocalDateTime timestamp;

	@Schema(description = "필드 유효성 검사 에러 목록")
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
