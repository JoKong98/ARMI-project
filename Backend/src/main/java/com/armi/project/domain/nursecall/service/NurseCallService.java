package com.armi.project.domain.nursecall.service;

import java.util.List;
import java.util.Optional;

import com.armi.project.domain.nursecall.dto.response.NurseCallListItemContext;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;

public interface NurseCallService {

	/**
	 * 간호사 호출을 생성합니다.
	 *
	 * @param missionId 연결할 미션 ID
	 * @param patientId 환자 ID
	 * @param priority 호출 우선순위
	 * @return 저장된 간호사 호출
	 */
	NurseCall createNurseCall(Long missionId, Long patientId, NurseCallPriority priority);

	/**
	 * 간호사 호출 ID 기준으로 호출을 조회합니다.
	 *
	 * @param nurseCallId 조회할 간호사 호출 ID
	 * @return 간호사 호출 엔티티
	 */
	NurseCall getNurseCall(Long nurseCallId);

	/**
	 * 간호사 호출 상태를 변경합니다.
	 *
	 * @param nurseCallId 상태를 변경할 간호사 호출 ID
	 * @param status 변경할 호출 상태
	 * @param staffId 처리 의료진 ID
	 * @return 변경된 간호사 호출
	 */
	NurseCall updateNurseCallStatus(Long nurseCallId, NurseCallStatus status, Long staffId);

	/**
	 * 간호사 호출 목록을 조회합니다.
	 *
	 * @param status 호출 상태 필터
	 * @param priority 호출 우선순위 필터
	 * @param patientId 환자 ID 필터
	 * @return 간호사 호출 목록
	 */
	List<NurseCallListItemContext> getNurseCallList(
		NurseCallStatus status,
		NurseCallPriority priority,
		Long patientId
	);

	/**
	 * 상태와 우선순위 기준으로 간호사 호출 개수를 조회합니다.
	 *
	 * @param status 호출 상태 필터
	 * @param priority 호출 우선순위 필터
	 * @return 호출 개수
	 */
	long countNurseCalls(NurseCallStatus status, NurseCallPriority priority);

	/**
	 * 환자 ID 기준으로 진행 중인 간호사 호출 존재 여부를 확인합니다.
	 *
	 * @param patientId 확인할 환자 ID
	 * @return 활성 간호사 호출 존재 여부
	 */
	boolean hasActiveEmergencyNurseCall(Long patientId);

	@Deprecated
	boolean hasActiveNurseCall(Long patientId);

	/**
	 * 환자 ID 기준으로 가장 최근 활성 간호사 호출을 조회합니다.
	 *
	 * @param patientId 조회할 환자 ID
	 * @return 활성 상태(PENDING, IN_PROGRESS) 간호사 호출 조회 결과
	 */
	Optional<NurseCall> findLatestActiveNurseCall(Long patientId);
}
