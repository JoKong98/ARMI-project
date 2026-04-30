package com.armi.project.domain.session.service;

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
}
