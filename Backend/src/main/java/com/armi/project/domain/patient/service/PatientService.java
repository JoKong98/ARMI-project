package com.armi.project.domain.patient.service;

import com.armi.project.domain.patient.dto.response.PatientHomeContext;

public interface PatientService {

	/**
	 * 환자 ID 기준으로 홈 화면에 필요한 환자 정보를 조회합니다.
	 *
	 * @param patientId 조회할 환자 ID
	 * @return 홈 화면 환자 컨텍스트
	 * @throws com.armi.project.common.exception.BusinessException 환자 정보를 찾을 수 없는 경우
	 */
	PatientHomeContext getHomeContext(Long patientId);

	/**
	 * Completes voice registration for a patient.
	 *
	 * @param patientId patient ID to complete voice registration for
	 * @throws com.armi.project.common.exception.BusinessException when patient information cannot be found
	 * @throws com.armi.project.common.exception.BusinessException when voice is already registered
	 */
	void completeVoiceRegistration(Long patientId);
}
