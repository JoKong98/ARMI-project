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
	 * 미션을 CANCELED 상태로 변경하고 사유를 저장합니다.
	 *
	 * @param mission 취소 처리할 미션
	 * @param reason 취소 사유
	 * @return 저장된 Mission 엔티티
	 */
	Mission cancelMission(Mission mission, String reason);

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
	 * 세션 ID 기준으로 가장 최근 실행 중인 미션을 조회합니다.
	 *
	 * @param sessionId 조회할 세션 ID
	 * @return 실행 중인 미션 조회 결과
	 */
	Optional<Mission> findLatestInProgressMission(Long sessionId);

	/**
	 * 미션을 RECEIVED → AI_PROCESSING → READY 순서로 전이합니다.
	 *
	 * @param missionId 상태를 전이할 미션 ID
	 * @return 저장된 Mission 엔티티
	 * @throws BusinessException 미션을 찾을 수 없는 경우
	 * @throws BusinessException 허용되지 않은 상태 전이인 경우
	 */
	Mission markReady(Long missionId);

	/**
	 * 미션을 IN_PROGRESS 상태로 전이합니다.
	 *
	 * @param missionId 상태를 전이할 미션 ID
	 * @return 저장된 Mission 엔티티
	 * @throws BusinessException 미션을 찾을 수 없는 경우
	 * @throws BusinessException 허용되지 않은 상태 전이인 경우
	 */
	Mission markInProgress(Long missionId);

	/**
	 * 미션을 CANCELED 상태로 전이하고 취소 사유를 저장합니다.
	 *
	 * @param missionId 취소할 미션 ID
	 * @param failReason 취소 사유
	 * @return 저장된 Mission 엔티티
	 * @throws BusinessException 미션을 찾을 수 없는 경우
	 * @throws BusinessException 허용되지 않은 상태 전이인 경우
	 */
	Mission cancelMission(Long missionId, String failReason);

	/**
	 * 세션 ID 기준으로 처리 중인 미션 존재 여부를 확인합니다.
	 *
	 * @param sessionId 확인할 세션 ID
	 * @return 활성 미션 존재 여부
	 */
	boolean hasActiveDeliveryMission(Long sessionId);

	@Deprecated
	boolean hasActiveMission(Long sessionId);

	/**
	 * 요청 ID 기준으로 가장 최근 갱신된 미션을 조회합니다.
	 *
	 * @param requestId 조회할 요청 ID
	 * @return 가장 최근 갱신된 미션
	 */
	Optional<Mission> findLatestByRequestId(Long requestId);

	/**
	 * 세션 ID 기준으로 가장 최근 활성 미션을 조회합니다.
	 *
	 * @param sessionId 조회할 세션 ID
	 * @return 활성 상태(RECEIVED, AI_PROCESSING, READY, IN_PROGRESS) 미션 조회 결과
	 */
	Optional<Mission> findLatestActiveMission(Long sessionId);
}
