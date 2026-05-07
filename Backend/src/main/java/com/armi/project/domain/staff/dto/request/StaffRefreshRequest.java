package com.armi.project.domain.staff.dto.request;

import jakarta.validation.constraints.NotBlank;
import io.swagger.v3.oas.annotations.media.Schema;

@Schema(description = "Staff refresh token request")
public record StaffRefreshRequest(
	@Schema(description = "Refresh token issued by login or refresh API", example = "r4nd0m-refresh-token")
	@NotBlank String refreshToken
) {
}
