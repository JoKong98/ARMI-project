package com.armi.project.domain.tablet.dto.response;

import io.swagger.v3.oas.annotations.media.Schema;

public record TabletHomeResponse(
	@Schema(description = "현재 병상에 연결된 환자 식별값")
	Long patientId,
	@Schema(description = "현재 병상에 연결된 환자 이름", example = "김범석")
	String patientName,
	@Schema(description = "병상 스테이션 식별값")
	Long bedStationId,
	@Schema(description = "태블릿 식별값", example = "TAB-05")
	String tabletId,
	@Schema(description = "병실 번호", example = "301")
	String roomCode,
	@Schema(description = "침상 번호", example = "1")
	String bedNumber,
	@Schema(description = "연결된 로봇 식별값", nullable = true, example = "RB-02")
	String robotId,
	@Schema(description = "DB 기준 로봇 상태", nullable = true, example = "ACTIVE")
	String robotStatus,
	@Schema(description = "로봇 요청 수행 가능 여부")
	boolean robotAvailable,
	@Schema(description = "현재 환자의 음성 등록 완료 여부")
	boolean voiceRegistered,
	@Schema(description = "홈 화면 초기 음성 상태", example = "IDLE")
	String voiceState,
	@Schema(description = "현재 진행 중인 대화 세션 존재 여부")
	boolean hasActiveSession,
	@Schema(description = "현재 처리 중인 요청/미션 존재 여부")
	boolean hasActiveMission,
	@Schema(description = "현재 진행 중인 간호사 호출 존재 여부")
	boolean hasActiveNurseCall
) {
}
