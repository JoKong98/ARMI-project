package com.armi.project.domain.patientmemory.dto.response;

import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;

import io.swagger.v3.oas.annotations.media.Schema;

@Schema(description = "환자 기억 조회 응답")
public record PatientMemoryResponse(
	@Schema(description = "기억 ID (UUID)", example = "550e8400-e29b-41d4-a716-446655440000")
	UUID memoryId,

	@Schema(description = "환자 ID", example = "1")
	Long patientId,

	@Schema(description = "세션 ID", example = "10")
	Long sessionId,

	@Schema(description = "기억 카테고리", example = "PROFILE")
	String memoryCategory,

	@Schema(description = "기억 유형", example = "preference")
	String memoryType,

	@Schema(description = "기억 내용 요약", example = "사과 주스를 오렌지 주스보다 더 좋아함")
	String content,

	@Schema(description = "근거 원문 발췌")
	String evidenceSnippet,

	@Schema(description = "중요도 (1~5)", example = "3")
	Integer importance,

	@Schema(description = "신뢰도 (0.0~1.0)", example = "0.95")
	BigDecimal confidence,

	@Schema(description = "세션 시작 시각")
	OffsetDateTime sessionStartedAt,

	@Schema(description = "원본 요청 ID 목록")
	List<Long> sourceRequestIds,

	@Schema(description = "원본 채팅 메시지 ID 목록")
	List<Long> sourceChatMessageIds,

	@Schema(description = "기억 저장 시각")
	OffsetDateTime createdAt
) {
}
