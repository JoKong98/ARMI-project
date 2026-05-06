package com.armi.project.domain.staff.dto.request;

import jakarta.validation.constraints.NotBlank;

public record StaffRefreshRequest(
	@NotBlank String refreshToken
) {
}
