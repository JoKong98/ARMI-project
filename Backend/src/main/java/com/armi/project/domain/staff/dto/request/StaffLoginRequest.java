package com.armi.project.domain.staff.dto.request;

import jakarta.validation.constraints.NotBlank;

public record StaffLoginRequest(
	@NotBlank String loginId,
	@NotBlank String password
) {
}
