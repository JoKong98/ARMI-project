package com.armi.project.domain.staff.dto.request;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;

@Schema(description = "Staff logout request")
public record StaffLogoutRequest(
	@Schema(description = "Refresh token to delete", example = "r4nd0m-refresh-token")
	@NotBlank
	String refreshToken
) {
}
