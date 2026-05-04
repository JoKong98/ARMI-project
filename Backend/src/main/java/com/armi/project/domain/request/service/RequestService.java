package com.armi.project.domain.request.service;

import com.armi.project.domain.request.entity.Request;

public interface RequestService {

	/**
	 * 새 요청을 RECEIVED 상태로 생성하고 저장합니다.
	 *
	 * @param sessionId 세션 ID
	 * @param patientId 환자 ID
	 * @return 저장된 Request 엔티티
	 */
	Request createRequest(Long sessionId, Long patientId);

	/**
	 * 환자 기준으로 처리 중인 요청 존재 여부를 확인합니다.
	 * AI_PROCESSING, PARSED, ACTION_PLANNED 상태를 활성으로 간주합니다.
	 *
	 * @param patientId 환자 ID
	 * @return 처리 중인 요청 존재 여부
	 */
	boolean hasActiveRequestByPatient(Long patientId);
}
