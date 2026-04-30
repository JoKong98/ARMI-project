package com.armi.project.domain.tablet.dto.response;

import java.util.List;

import io.swagger.v3.oas.annotations.media.Schema;

public record TabletHomeResponse(
	@Schema(description = "환자 식별값")
	Long patientId,
	@Schema(description = "병상 스테이션 식별값")
	Long bedStationId,
	@Schema(description = "태블릿 식별값")
	String tabletId,
	@Schema(description = "연결된 로봇 식별값")
	String robotId,
	@Schema(description = "로봇 요청 수행 가능 여부")
	boolean robotAvailable,
	@Schema(description = "현재 진행 중인 대화 세션 존재 여부")
	boolean hasActiveSession,
	@Schema(description = "현재 처리 중인 요청 존재 여부")
	boolean hasActiveMission,
	@Schema(description = "현재 진행 중인 간호사 호출 존재 여부")
	boolean hasActiveNurseCall,
	@Schema(description = "현재 음성 상태", example = "IDLE")
	String voiceState,
	@Schema(description = "빠른 요청 버튼 목록")
	List<QuickActionItem> quickActions
) {
}
