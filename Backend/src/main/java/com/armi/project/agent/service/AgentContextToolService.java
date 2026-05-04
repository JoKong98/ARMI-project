package com.armi.project.agent.service;

import com.armi.project.agent.dto.request.AgentContextToolRequest;
import com.armi.project.agent.dto.response.AgentContextToolResponse;

public interface AgentContextToolService {

	/**
	 * Agent가 요청한 세션 문맥 정보를 조회합니다.
	 *
	 * @param request 문맥 조회 조건
	 * @return Agent Tool 문맥 응답
	 */
	AgentContextToolResponse getContext(AgentContextToolRequest request);
}
