package com.armi.project.domain.tablet.dto.response;

import io.swagger.v3.oas.annotations.media.Schema;
import java.time.OffsetDateTime;

@Schema(
	name = "ReturnHomeResponse",
	description = "태블릿 버튼 기반 Return Home 명령 접수 응답",
	example = """
		{
		  "missionId": 103,
		  "requestId": 701,
		  "robotId": "ROB-001",
		  "missionStatus": "READY",
		  "taskStatus": "RECEIVED",
		  "controlRequestId": "ctrl-2f8a9c7e",
		  "acceptedAt": "2026-05-17T21:30:00+09:00"
		}
		"""
)
public record ReturnHomeResponse(
	@Schema(description = "Return Home 명령으로 생성된 미션 식별값", example = "103")
	Long missionId,

	@Schema(description = "Return Home 버튼 요청으로 생성된 요청 식별값", example = "701")
	Long requestId,

	@Schema(description = "Return Home 명령 대상 로봇 식별값", example = "ROB-001")
	String robotId,

	@Schema(description = "Backend 기준 미션 대표 상태", example = "READY")
	String missionStatus,

	@Schema(description = "Control PC 기준 작업 상태", example = "RECEIVED")
	String taskStatus,

	@Schema(description = "Control PC SubmitTask 추적 식별값", example = "ctrl-2f8a9c7e")
	String controlRequestId,

	@Schema(
		description = "Backend가 Return Home 명령을 접수한 시각",
		example = "2026-05-17T21:30:00+09:00"
	)
	OffsetDateTime acceptedAt
) {
}
