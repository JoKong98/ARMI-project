package com.armi.project.domain.staff.dto.request;

import io.swagger.v3.oas.annotations.media.Schema;

@Schema(description = "Staff logout request")
public record StaffLogoutRequest(
	@Schema(description = "Refresh token to delete. Optional for backward compatibility.", example = "r4nd0m-refresh-token")
	String refreshToken
) {
}
