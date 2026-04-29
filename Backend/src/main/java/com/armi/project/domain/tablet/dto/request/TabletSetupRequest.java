package com.armi.project.domain.tablet.dto.request;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;

@Schema(description = "태블릿 초기 설정 요청")
public record TabletSetupRequest(
	@Schema(description = "태블릿 식별자", example = "TAB-001")
	@NotBlank
	String tabletId,

	@Schema(description = "초기 설정 비밀번호", example = "hospital-setup-password")
	@NotBlank
	String setupPassword
) {
}
