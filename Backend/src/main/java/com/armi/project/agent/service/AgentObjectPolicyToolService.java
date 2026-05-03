package com.armi.project.agent.service;

import com.armi.project.agent.dto.request.AgentObjectPolicyToolRequest;
import com.armi.project.agent.dto.response.AgentObjectPolicyToolResponse;

public interface AgentObjectPolicyToolService {

	/**
	 * 후보 물품의 로봇 전달 정책을 조회합니다.
	 *
	 * @param request 물품 정책 조회 요청
	 * @return 물품 정책 조회 결과
	 * @throws com.armi.project.common.exception.BusinessException AGENT_TOOL_400_INVALID_OBJECT_POLICY_REQUEST - 필수 필드 누락
	 * @throws com.armi.project.common.exception.BusinessException AGENT_TOOL_400_EMPTY_CANDIDATE_OBJECT - 후보 물품명 공백
	 */
	AgentObjectPolicyToolResponse getObjectPolicy(AgentObjectPolicyToolRequest request);
}
