package com.armi.project.agent.service;

import com.armi.project.agent.dto.request.AgentObjectPolicyToolRequest;
import com.armi.project.agent.dto.response.AgentObjectPolicyToolResponse;

public interface AgentObjectPolicyToolService {

	/**
	 * 후보 물품의 로봇 전달 정책을 조회합니다.
	 *
	 * @param request 물품 정책 조회 요청
	 * @return 물품 정책 조회 결과
	 * @throws BusinessException 필수 필드가 누락되거나 형식이 올바르지 않은 경우
	 * @throws BusinessException 후보 물품명이 공백인 경우
	 * @throws BusinessException 세션-환자-태블릿 정합성이 맞지 않는 경우
	 */
	AgentObjectPolicyToolResponse getObjectPolicy(AgentObjectPolicyToolRequest request);
}
