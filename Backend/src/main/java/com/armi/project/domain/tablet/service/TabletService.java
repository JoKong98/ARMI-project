package com.armi.project.domain.tablet.service;

import com.armi.project.domain.tablet.entity.Tablet;

public interface TabletService {

	/**
	 * 태블릿 ID로 활성 상태의 태블릿을 조회합니다.
	 *
	 * @param tabletId 조회할 태블릿 ID
	 * @return 활성 상태의 태블릿
	 * @throws com.armi.project.common.exception.BusinessException 태블릿이 존재하지 않는 경우
	 * @throws com.armi.project.common.exception.BusinessException 태블릿이 ACTIVE 상태가 아닌 경우
	 */
	Tablet getActiveTablet(String tabletId);
}
