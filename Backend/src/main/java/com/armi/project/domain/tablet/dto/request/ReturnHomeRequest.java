package com.armi.project.domain.tablet.dto.request;

import io.swagger.v3.oas.annotations.media.Schema;

public record ReturnHomeRequest(
	@Schema(description = "Return Home 요청 사유", example = "Emergency stop recovery")
	String reason
) {
}
