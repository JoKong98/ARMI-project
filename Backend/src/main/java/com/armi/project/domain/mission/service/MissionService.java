package com.armi.project.domain.mission.service;

public interface MissionService {

	/**
	 * 세션 ID 기준으로 처리 중인 미션 존재 여부를 확인합니다.
	 *
	 * @param sessionId 확인할 세션 ID
	 * @return 활성 미션 존재 여부
	 */
	boolean hasActiveMission(Long sessionId);
}
