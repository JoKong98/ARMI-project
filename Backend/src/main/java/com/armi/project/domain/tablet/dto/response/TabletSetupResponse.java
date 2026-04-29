package com.armi.project.domain.tablet.dto.response;

import io.swagger.v3.oas.annotations.media.Schema;

@Schema(description = "태블릿 초기 설정 응답")
public record TabletSetupResponse(
	@Schema(description = "태블릿 식별자", example = "TAB-001")
	String tabletId,

	@Schema(description = "태블릿에 매핑된 환자 ID", example = "1")
	Long patientId,

	@Schema(description = "태블릿에 매핑된 병상 스테이션 ID", example = "10")
	Long bedStationId,

	@Schema(description = "병상 스테이션에 매핑된 로봇 ID", example = "ROB-001")
	String robotId,

	@Schema(description = "태블릿 인증에 사용할 JWT access token", example = "eyJhbGciOiJIUzI1NiJ9...")
	String accessToken,

	@Schema(description = "토큰 타입", example = "Bearer")
	String tokenType,

	@Schema(description = "토큰 만료까지 남은 시간(초)", example = "86400")
	long expiresIn
) {
}
