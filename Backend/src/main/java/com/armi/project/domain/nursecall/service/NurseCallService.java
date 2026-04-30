package com.armi.project.domain.nursecall.service;

public interface NurseCallService {

	/**
	 * 환자 ID 기준으로 진행 중인 간호사 호출 존재 여부를 확인합니다.
	 *
	 * @param patientId 확인할 환자 ID
	 * @return 활성 간호사 호출 존재 여부
	 */
	boolean hasActiveNurseCall(Long patientId);
}
