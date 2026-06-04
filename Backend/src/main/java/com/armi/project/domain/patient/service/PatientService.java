package com.armi.project.domain.patient.service;

import java.util.List;

import com.armi.project.domain.patient.dto.response.PatientHomeContext;
import com.armi.project.domain.patient.dto.response.PatientListItemContext;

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
	 * 환자의 입원 상태를 검증합니다.
	 *
	 * @param patientId 검증할 환자 ID
	 * @throws com.armi.project.common.exception.BusinessException 환자가 존재하지 않는 경우
	 * @throws com.armi.project.common.exception.BusinessException 환자 상태가 ADMITTED가 아닌 경우
	 */
	void validateAdmittedStatus(Long patientId);

	/**
	 * Completes voice registration for a patient.
	 *
	 * @param patientId patient ID to complete voice registration for
	 * @throws com.armi.project.common.exception.BusinessException when patient information cannot be found
	 * @throws com.armi.project.common.exception.BusinessException when voice is already registered
	 */
	void completeVoiceRegistration(Long patientId);

	/**
	 * 환자 ID 기준으로 환자 존재 여부를 검증합니다.
	 *
	 * @param patientId 검증할 환자 ID
	 * @throws com.armi.project.common.exception.BusinessException 환자가 존재하지 않는 경우
	 */
	void validatePatientExists(Long patientId);

	/**
	 * 스태프용 입원 환자 목록을 조회합니다.
	 *
	 * @param name 이름 검색어 (부분 일치, null이면 전체 조회)
	 * @return 입원 중인 환자 목록
	 */
	List<PatientListItemContext> getPatientList(String name);
}
