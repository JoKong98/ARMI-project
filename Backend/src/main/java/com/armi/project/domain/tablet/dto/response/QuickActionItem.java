package com.armi.project.domain.tablet.dto.response;

import io.swagger.v3.oas.annotations.media.Schema;

public record QuickActionItem(
	@Schema(description = "빠른 요청 코드", example = "WATER")
	String code,
	@Schema(description = "빠른 요청 표시 텍스트", example = "물 가져다줘")
	String label
) {
}
