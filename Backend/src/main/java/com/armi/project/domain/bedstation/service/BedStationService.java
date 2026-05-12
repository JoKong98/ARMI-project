package com.armi.project.domain.bedstation.service;

import com.armi.project.domain.bedstation.dto.response.BedStationSetupContext;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;

public interface BedStationService {

	/**
	 * 태블릿 ID 기준으로 병상 스테이션의 컨텍스트 정보를 조회합니다.
	 *
	 * @param tabletId 조회할 태블릿 ID
	 * @return 병상 스테이션 ID, 환자 ID, 로봇 ID를 포함한 컨텍스트
	 * @throws com.armi.project.common.exception.BusinessException 태블릿에 연결된 병상 스테이션이 없는 경우
	 * @throws com.armi.project.common.exception.BusinessException 병상 스테이션에 환자가 배정되지 않은 경우
	 */
	BedStationSetupContext getBedStationContextByTabletId(String tabletId);

	/**
	 * 태블릿 ID 기준으로 홈 화면에 필요한 병상, 환자, 로봇 컨텍스트를 조회합니다.
	 *
	 * @param tabletId 조회할 태블릿 ID
	 * @return 홈 화면 병상 컨텍스트
	 * @throws com.armi.project.common.exception.BusinessException 태블릿에 연결된 병상 스테이션이 없는 경우
	 * @throws com.armi.project.common.exception.BusinessException 병상 스테이션에 환자가 배정되지 않은 경우
	 */
	BedStationHomeContext getHomeContextByTabletId(String tabletId);
}
