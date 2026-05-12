package com.armi.project.domain.staff.dto.request;

import jakarta.validation.constraints.NotBlank;
import io.swagger.v3.oas.annotations.media.Schema;

@Schema(description = "Staff login request")
public record StaffLoginRequest(
	@Schema(description = "Staff login ID", example = "staff01")
	@NotBlank String loginId,

	@Schema(description = "Staff password", example = "password1234")
	@NotBlank String password
) {
}
