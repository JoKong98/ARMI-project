package com.armi.project.domain.quickaction.service;

import java.util.List;

import com.armi.project.domain.quickaction.entity.QuickAction;

public interface QuickActionService {

	/**
	 * 활성화된 빠른 요청 버튼 목록을 조회합니다.
	 *
	 * @return 표시 순서로 정렬된 활성 빠른 요청 버튼 목록
	 */
	List<QuickAction> getActiveQuickActions();
}
