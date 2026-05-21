package com.armi.project.domain.patientmemory.dto.request;

import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

@Schema(description = "환자 기억 저장 요청 (memory-worker 전용)")
public record SavePatientMemoryRequest(
	@Schema(description = "Vertex AI 벡터 데이터포인트 ID (UUID)", example = "550e8400-e29b-41d4-a716-446655440000")
	@NotNull
	UUID datapointId,

	@Schema(description = "환자 ID", example = "1")
	@NotNull
	Long patientId,

	@Schema(description = "세션 ID", example = "10")
	@NotNull
	Long sessionId,

	@Schema(description = "태블릿 ID", example = "TAB-01")
	@NotBlank
	String tabletId,

	@Schema(description = "병상 스테이션 ID", example = "5")
	Long bedStationId,

	@Schema(description = "세션 시작 시각")
	@NotNull
	OffsetDateTime sessionStartedAt,

	@Schema(description = "세션 종료 시각")
	OffsetDateTime sessionEndedAt,

	@Schema(description = "기억 카테고리 (PROFILE / EPISODIC / CORRECTION)", example = "PROFILE")
	@NotBlank
	String memoryCategory,

	@Schema(description = "기억 유형", example = "preference")
	@NotBlank
	String memoryType,

	@Schema(description = "기억 내용 요약", example = "사과 주스를 오렌지 주스보다 더 좋아함")
	@NotBlank
	String content,

	@Schema(description = "임베딩용 청크 텍스트", example = "사과 주스가 오렌지 주스보다 더 좋아요")
	@NotBlank
	String chunkText,

	@Schema(description = "근거 원문 발췌", example = "오렌지 주스보다 사과 주스가 더 좋아요")
	@NotBlank
	String evidenceSnippet,

	@Schema(description = "원본 요청 ID 목록")
	@NotEmpty
	List<Long> sourceRequestIds,

	@Schema(description = "원본 채팅 메시지 ID 목록")
	@NotEmpty
	List<Long> sourceChatMessageIds,

	@Schema(description = "중요도 (1~5)", example = "3")
	@NotNull
	Integer importance,

	@Schema(description = "신뢰도 (0.0~1.0)", example = "0.95")
	@NotNull
	BigDecimal confidence,

	@Schema(description = "임베딩 모델명", example = "text-embedding-005")
	@NotBlank
	String embeddingModel
) {
}
