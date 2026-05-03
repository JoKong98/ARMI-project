package com.armi.project.domain.patient.exception;

import org.springframework.http.HttpStatus;

import com.armi.project.common.exception.ErrorCode;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum PatientErrorCode implements ErrorCode {

	VOICE_ALREADY_REGISTERED(HttpStatus.CONFLICT, "PATIENT_409_VOICE_ALREADY_REGISTERED", "Voice is already registered."),
	PATIENT_NOT_FOUND(HttpStatus.NOT_FOUND, "PATIENT_404_NOT_FOUND", "환자를 찾을 수 없습니다."),
	PATIENT_NOT_ADMITTED(HttpStatus.BAD_REQUEST, "PATIENT_400_NOT_ADMITTED", "현재 입원 중인 환자가 아닙니다.");

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
