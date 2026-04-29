package com.armi.project.domain.tablet.dto.request;

import jakarta.validation.constraints.NotBlank;

public record TabletSetupRequest(
	@NotBlank String tabletId,
	@NotBlank String setupPassword
) {
}
