package com.armi.project.domain.request.service;

import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;

public interface RequestService {

	Request getRequest(Long requestId);

	/**
	 * 새 요청을 RECEIVED 상태로 생성하고 저장합니다.
	 *
	 * @param sessionId 세션 ID
	 * @param patientId 환자 ID
	 * @return 저장된 Request 엔티티
	 */
	Request createRequest(Long sessionId, Long patientId);

	/**
	 * 요청 상태를 변경하고 저장합니다.
	 *
	 * @param request 상태를 변경할 요청
	 * @param status 변경할 요청 상태
	 * @return 저장된 Request 엔티티
	 */
	Request changeStatus(Request request, RequestStatus status);

	/**
	 * 요청을 FAILED 상태로 변경하고 저장합니다.
	 *
	 * @param request 실패 처리할 요청
	 * @return 저장된 Request 엔티티
	 */
	Request failRequest(Request request);

	/**
	 * 세션 기준으로 처리 중인 요청 존재 여부를 확인합니다.
	 * AI_PROCESSING, PARSED, ACTION_PLANNED 상태를 활성으로 간주합니다.
	 *
	 * @param sessionId 세션 ID
	 * @return 처리 중인 요청 존재 여부
	 */
	boolean hasActiveConversationRequest(Long sessionId);

	@Deprecated
	boolean hasActiveRequestByPatient(Long patientId);
}
