package com.armi.project.domain.session.service;

import java.util.List;
import java.util.Optional;

import com.armi.project.domain.session.entity.Session;

public interface SessionService {

	/**
	 * 태블릿 ID 기준으로 현재 진행 중인 세션 존재 여부를 확인합니다.
	 *
	 * @param tabletId 확인할 태블릿 ID
	 * @return 활성 세션 존재 여부
	 */
	boolean hasActiveSession(String tabletId);

	/**
	 * 태블릿 ID 기준으로 현재 진행 중인 세션을 조회합니다.
	 *
	 * @param tabletId 조회할 태블릿 ID
	 * @return 활성 세션
	 */
	Optional<Session> findActiveSession(String tabletId);

	List<Session> findActiveSessions();

	/**
	 * 세션 ID 기준으로 세션을 조회합니다.
	 *
	 * @param sessionId 조회할 세션 ID
	 * @return 세션 엔티티
	 */
	Session getSession(Long sessionId);

	/**
	 * 활성 세션을 조회하거나 없으면 새로 생성합니다.
	 *
	 * @param patientId    환자 ID
	 * @param tabletId     태블릿 ID
	 * @param bedStationId 병상 스테이션 ID
	 * @return 기존 활성 세션 또는 새로 생성된 세션
	 */
	Session getOrCreateSession(Long patientId, String tabletId, Long bedStationId);

	Session endSession(Long sessionId);
}
