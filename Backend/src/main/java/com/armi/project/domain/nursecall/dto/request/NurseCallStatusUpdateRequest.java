package com.armi.project.domain.nursecall.dto.request;

import jakarta.validation.constraints.NotBlank;

public record NurseCallStatusUpdateRequest(
	@NotBlank String nurseCallStatus
) {
}
