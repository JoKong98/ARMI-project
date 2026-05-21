package com.armi.project.domain.bedstation.exception;

import com.armi.project.common.exception.ErrorCode;
import lombok.Getter;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;

@Getter
@RequiredArgsConstructor
public enum BedStationErrorCode implements ErrorCode {

	BED_STATION_NOT_FOUND(HttpStatus.NOT_FOUND, "BED_STATION_404", "태블릿에 연결된 병상 스테이션을 찾을 수 없습니다."),
	PATIENT_MAPPING_NOT_FOUND(HttpStatus.NOT_FOUND, "BED_STATION_404_PATIENT_MAPPING", "현재 태블릿에 연결된 환자 정보가 없습니다.");

	private final HttpStatus httpStatus;
	private final String code;
	private final String message;
}
