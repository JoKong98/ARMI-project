package com.armi.project.domain.staff.dto.response;

import io.swagger.v3.oas.annotations.media.Schema;

@Schema(description = "Staff logout response")
public record StaffLogoutResponse(
	@Schema(description = "Whether logout was processed", example = "true")
	boolean loggedOut
) {
}
