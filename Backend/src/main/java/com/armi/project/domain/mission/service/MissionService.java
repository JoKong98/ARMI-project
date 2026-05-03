package com.armi.project.domain.mission.service;

import com.armi.project.domain.mission.entity.Mission;

public interface MissionService {

	/**
	 * 미션 ID 기준으로 미션을 조회합니다.
	 *
	 * @param missionId 조회할 미션 ID
	 * @return 미션 엔티티
	 */
	Mission getMission(Long missionId);

	/**
	 * 세션 ID 기준으로 처리 중인 미션 존재 여부를 확인합니다.
	 *
	 * @param sessionId 확인할 세션 ID
	 * @return 활성 미션 존재 여부
	 */
	boolean hasActiveMission(Long sessionId);
}
