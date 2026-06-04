package com.armi.project.domain.staff.service;

import com.armi.project.domain.staff.entity.Staff;

public interface StaffService {

	/**
	 * loginId로 의료진 계정을 조회합니다.
	 *
	 * @param loginId 조회할 의료진 로그인 ID
	 * @return 의료진 계정 정보
	 * @throws com.armi.project.common.exception.BusinessException 계정이 존재하지 않는 경우
	 */
	Staff getByLoginId(String loginId);
}
