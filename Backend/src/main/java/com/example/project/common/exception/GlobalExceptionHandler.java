package com.example.project.common.exception;

import com.example.project.common.response.ErrorResponse;
import jakarta.servlet.http.HttpServletRequest;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.util.List;

@Slf4j
@RestControllerAdvice
public class GlobalExceptionHandler {

	@ExceptionHandler(MethodArgumentNotValidException.class)
	protected ResponseEntity<ErrorResponse> handleMethodArgumentNotValidException(
			MethodArgumentNotValidException e, HttpServletRequest request) {
		List<ErrorResponse.FieldError> fieldErrors = e.getBindingResult().getFieldErrors().stream()
			.map(error -> new ErrorResponse.FieldError(error.getField(), error.getDefaultMessage()))
			.toList();
		log.warn("Validation failed: uri={}, errors={}", request.getRequestURI(), fieldErrors);
		ErrorResponse body = ErrorResponse.of(CommonErrorCode.INVALID_INPUT_VALUE, request.getRequestURI(), fieldErrors);
		return ResponseEntity.status(body.getStatus()).body(body);
	}

	@ExceptionHandler(BusinessException.class)
	protected ResponseEntity<ErrorResponse> handleBusinessException(BusinessException e, HttpServletRequest request) {
		log.warn("BusinessException: uri={}, message={}", request.getRequestURI(), e.getMessage());
		ErrorResponse body = ErrorResponse.of(e.getErrorCode(), request.getRequestURI());
		return ResponseEntity.status(body.getStatus()).body(body);
	}

	@ExceptionHandler(Exception.class)
	protected ResponseEntity<ErrorResponse> handleException(Exception e, HttpServletRequest request) {
		log.error("Unhandled exception: uri={}", request.getRequestURI(), e);
		ErrorResponse body = ErrorResponse.of(CommonErrorCode.INTERNAL_SERVER_ERROR, request.getRequestURI());
		return ResponseEntity.status(body.getStatus()).body(body);
	}
}
