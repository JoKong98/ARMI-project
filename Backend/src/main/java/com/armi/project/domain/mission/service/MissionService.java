package com.armi.project.domain.mission.service;

import java.util.Optional;

import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.entity.MissionStatus;

public interface MissionService {

	/**
	 * 새 미션을 RECEIVED 상태로 생성하고 저장합니다.
	 *
	 * @param requestId 연결된 요청 ID
	 * @param sessionId 세션 ID
	 * @param taskType 작업 유형
	 * @param intent 세부 의도
	 * @param inputType 입력 유형
	 * @return 저장된 Mission 엔티티
	 */
	Mission createMission(Long requestId, Long sessionId, TaskType taskType, Intent intent, InputType inputType);

	/**
	 * Agent 계획 호출 전에 사용할 UNKNOWN 미션을 RECEIVED 상태로 생성하고 저장합니다.
	 *
	 * @param requestId 연결된 요청 ID
	 * @param sessionId 세션 ID
	 * @param inputType 입력 유형
	 * @return 저장된 Mission 엔티티
	 */
	Mission createAgentPlanMission(Long requestId, Long sessionId, InputType inputType);

	/**
	 * 미션 상태를 변경하고 저장합니다.
	 *
	 * @param mission 상태를 변경할 미션
	 * @param status 변경할 미션 상태
	 * @return 저장된 Mission 엔티티
	 */
	Mission changeStatus(Mission mission, MissionStatus status);

	/**
	 * 미션을 FAILED 상태로 변경하고 저장합니다.
	 *
	 * @param mission 실패 처리할 미션
	 * @param reason 실패 사유
	 * @return 저장된 Mission 엔티티
	 */
	Mission failMission(Mission mission, String reason);

	/**
	 * 미션 ID 기준으로 미션을 조회합니다.
	 *
	 * @param missionId 조회할 미션 ID
	 * @return 미션 엔티티
	 */
	Mission getMission(Long missionId);

	/**
	 * 미션 ID 기준으로 미션을 조회합니다.
	 *
	 * @param missionId 조회할 미션 ID
	 * @return 미션 조회 결과
	 */
	Optional<Mission> findMission(Long missionId);

	/**
	 * Finds a mission by request ID.
	 *
	 * @param requestId request ID linked to the mission
	 * @return mission lookup result
	 */
	Optional<Mission> findMissionByRequestId(Long requestId);

	/**
	 * 세션 ID 기준으로 처리 중인 미션 존재 여부를 확인합니다.
	 *
	 * @param sessionId 확인할 세션 ID
	 * @return 활성 미션 존재 여부
	 */
	boolean hasActiveMission(Long sessionId);
}
