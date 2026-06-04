package com.armi.project.domain.tablet.dto.response;

import java.time.OffsetDateTime;

import io.swagger.v3.oas.annotations.media.Schema;

public record PatientRequestCreateResponse(

	@Schema(description = "생성된 요청 ID", example = "7001")
	Long requestId,

	@Schema(description = "세션 ID", example = "3001")
	Long sessionId,

	@Schema(description = "생성된 채팅 메시지 ID", example = "11001")
	Long chatMessageId,

	@Schema(description = "요청 처리 상태", example = "RECEIVED")
	String requestStatus,

	@Schema(description = "요청 접수 시각 (ISO 8601 with offset)", example = "2026-04-24T10:29:10+09:00")
	OffsetDateTime acceptedAt
) {
}
