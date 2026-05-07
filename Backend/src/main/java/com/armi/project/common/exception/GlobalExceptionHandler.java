package com.armi.project.common.exception;

import com.armi.project.agent.exception.AgentClientErrorCode;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.common.response.ErrorResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.ConstraintViolationException;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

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

	@ExceptionHandler(ConstraintViolationException.class)
	protected ResponseEntity<ErrorResponse> handleConstraintViolationException(
			ConstraintViolationException e, HttpServletRequest request) {
		List<ErrorResponse.FieldError> fieldErrors = e.getConstraintViolations().stream()
			.map(v -> new ErrorResponse.FieldError(v.getPropertyPath().toString(), v.getMessage()))
			.toList();
		log.warn("Constraint violation: uri={}, errors={}", request.getRequestURI(), fieldErrors);
		ErrorResponse body = ErrorResponse.of(CommonErrorCode.INVALID_INPUT_VALUE, request.getRequestURI(), fieldErrors);
		return ResponseEntity.status(body.getStatus()).body(body);
	}

	@ExceptionHandler(MethodArgumentTypeMismatchException.class)
	protected ResponseEntity<ErrorResponse> handleMethodArgumentTypeMismatchException(
			MethodArgumentTypeMismatchException e, HttpServletRequest request) {
		log.warn("Type mismatch: uri={}, param={}", request.getRequestURI(), e.getName());
		ErrorResponse body = ErrorResponse.of(CommonErrorCode.INVALID_TYPE_VALUE, request.getRequestURI());
		return ResponseEntity.status(body.getStatus()).body(body);
	}

	@ExceptionHandler(HttpMessageNotReadableException.class)
	protected ResponseEntity<ErrorResponse> handleHttpMessageNotReadableException(
			HttpMessageNotReadableException e, HttpServletRequest request) {
		log.warn("Message not readable: uri={}", request.getRequestURI());
		ErrorResponse body = ErrorResponse.of(CommonErrorCode.MESSAGE_NOT_READABLE, request.getRequestURI());
		return ResponseEntity.status(body.getStatus()).body(body);
	}

	@ExceptionHandler(HttpRequestMethodNotSupportedException.class)
	protected ResponseEntity<ErrorResponse> handleHttpRequestMethodNotSupportedException(
			HttpRequestMethodNotSupportedException e, HttpServletRequest request) {
		log.warn("Method not allowed: uri={}, method={}", request.getRequestURI(), e.getMethod());
		ErrorResponse body = ErrorResponse.of(CommonErrorCode.METHOD_NOT_ALLOWED, request.getRequestURI());
		return ResponseEntity.status(body.getStatus()).body(body);
	}

	@ExceptionHandler(NoResourceFoundException.class)
	protected ResponseEntity<ErrorResponse> handleNoResourceFoundException(
			NoResourceFoundException e, HttpServletRequest request) {
		log.warn("Resource not found: uri={}", request.getRequestURI());
		ErrorResponse body = ErrorResponse.of(CommonErrorCode.RESOURCE_NOT_FOUND, request.getRequestURI());
		return ResponseEntity.status(body.getStatus()).body(body);
	}

	@ExceptionHandler(AccessDeniedException.class)
	protected ResponseEntity<ErrorResponse> handleAccessDeniedException(
			AccessDeniedException e, HttpServletRequest request) {
		log.warn("Access denied: uri={}", request.getRequestURI());
		ErrorResponse body = ErrorResponse.of(SecurityErrorCode.FORBIDDEN, request.getRequestURI());
		return ResponseEntity.status(body.getStatus()).body(body);
	}

	@ExceptionHandler(BusinessException.class)
	protected ResponseEntity<ErrorResponse> handleBusinessException(BusinessException e, HttpServletRequest request) {
		log.warn("BusinessException: uri={}, message={}", request.getRequestURI(), e.getMessage());
		ErrorResponse body = ErrorResponse.of(e.getErrorCode(), request.getRequestURI());
		return ResponseEntity.status(body.getStatus()).body(body);
	}

	@ExceptionHandler(AgentClientException.class)
	protected ResponseEntity<ErrorResponse> handleAgentClientException(
			AgentClientException e, HttpServletRequest request) {
		log.warn(
			"AgentClientException: uri={}, failureType={}, message={}",
			request.getRequestURI(),
			e.getFailureType(),
			e.getMessage()
		);
		ErrorResponse body = ErrorResponse.of(
			AgentClientErrorCode.from(e.getFailureType()),
			request.getRequestURI()
		);
		return ResponseEntity.status(body.getStatus()).body(body);
	}

	@ExceptionHandler(Exception.class)
	protected ResponseEntity<ErrorResponse> handleException(Exception e, HttpServletRequest request) {
		log.error("Unhandled exception: uri={}", request.getRequestURI(), e);
		ErrorResponse body = ErrorResponse.of(CommonErrorCode.INTERNAL_SERVER_ERROR, request.getRequestURI());
		return ResponseEntity.status(body.getStatus()).body(body);
	}
}
