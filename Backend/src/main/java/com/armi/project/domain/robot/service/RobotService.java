package com.armi.project.domain.robot.service;

import com.armi.project.domain.robot.dto.response.RobotHomeContext;

public interface RobotService {

	/**
	 * 로봇 ID 기준으로 로봇 가용 여부를 확인합니다.
	 *
	 * @param robotId 확인할 로봇 ID
	 * @return 로봇이 ACTIVE 상태이면 true, robotId가 null이거나 미등록이면 false
	 */
	boolean isRobotAvailable(String robotId);

	/**
	 * 로봇 ID 기준으로 홈 화면에 필요한 로봇 정보를 조회합니다.
	 *
	 * @param robotId 조회할 로봇 ID
	 * @return 홈 화면 로봇 컨텍스트
	 */
	RobotHomeContext getHomeContext(String robotId);
}
