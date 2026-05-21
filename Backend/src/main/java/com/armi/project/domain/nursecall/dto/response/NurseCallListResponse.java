package com.armi.project.domain.nursecall.dto.response;

import java.time.OffsetDateTime;
import java.util.List;

import io.swagger.v3.oas.annotations.media.Schema;

public record NurseCallListResponse(
	@Schema(description = "간호사 호출 목록 요약")
	NurseCallSummaryResponse summary,
	@Schema(description = "간호사 호출 목록")
	List<NurseCallItemResponse> items
) {

	public record NurseCallSummaryResponse(
		@Schema(description = "전체 호출 수", example = "15")
		long all,
		@Schema(description = "대기 중 호출 수", example = "3")
		long pending,
		@Schema(description = "처리 중 호출 수", example = "2")
		long inProgress,
		@Schema(description = "처리 완료 호출 수", example = "10")
		long resolved
	) {
	}

	public record NurseCallItemResponse(
		@Schema(description = "간호사 호출 ID", example = "9001")
		Long nurseCallId,
		@Schema(description = "연결된 미션 ID", example = "5008")
		Long missionId,
		@Schema(description = "환자 ID", example = "101")
		Long patientId,
		@Schema(description = "환자 이름", example = "김수현")
		String patientName,
		@Schema(description = "환자 나이", example = "72")
		Integer patientAge,
		@Schema(description = "환자 성별", example = "FEMALE")
		String patientSex,
		@Schema(description = "병상 ID", example = "12")
		Long bedStationId,
		@Schema(description = "병실 코드", example = "501")
		String roomCode,
		@Schema(description = "병상 번호", example = "A")
		String bedNumber,
		@Schema(description = "호출 우선순위", example = "EMERGENCY")
		String priority,
		@Schema(description = "간호사 호출 상태", example = "PENDING")
		String nurseCallStatus,
		@Schema(description = "호출 사유 (환자 발화 원문). 원문이 없으면 기본 문구를 반환합니다.", example = "수액이 다 들어간 것 같아요, 와주세요.")
		String requestText,
		@Schema(description = "호출 생성 시각", example = "2026-04-27T10:30:00+09:00")
		OffsetDateTime createdAt,
		@Schema(description = "호출 처리 완료 시각", example = "2026-04-27T10:40:00+09:00", nullable = true)
		OffsetDateTime resolvedAt
	) {
	}
}
