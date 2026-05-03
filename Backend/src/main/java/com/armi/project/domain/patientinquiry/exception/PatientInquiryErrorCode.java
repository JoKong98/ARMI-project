package com.armi.project.domain.patientinquiry.exception;

import org.springframework.http.HttpStatus;

import com.armi.project.common.exception.ErrorCode;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum PatientInquiryErrorCode implements ErrorCode {

	INVALID_STATUS(
		HttpStatus.BAD_REQUEST,
		"PATIENT_INQUIRY_400_INVALID_STATUS",
		"올바르지 않은 문의 상태입니다."
	),
	INVALID_CATEGORY(
		HttpStatus.BAD_REQUEST,
		"PATIENT_INQUIRY_400_INVALID_CATEGORY",
		"올바르지 않은 문의 분류입니다."
	),
	MEMO_TOO_LONG(
		HttpStatus.BAD_REQUEST,
		"PATIENT_INQUIRY_400_MEMO_TOO_LONG",
		"메모 길이가 허용 범위를 초과했습니다."
	),
	NOT_FOUND(HttpStatus.NOT_FOUND, "PATIENT_INQUIRY_404_NOT_FOUND", "존재하지 않는 문의입니다."),
	ALREADY_RESOLVED(HttpStatus.CONFLICT, "PATIENT_INQUIRY_409_ALREADY_RESOLVED", "이미 완료된 문의입니다."),
	INVALID_STATUS_TRANSITION(
		HttpStatus.CONFLICT,
		"PATIENT_INQUIRY_409_INVALID_STATUS_TRANSITION",
		"허용되지 않는 상태 변경입니다."
	);

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
