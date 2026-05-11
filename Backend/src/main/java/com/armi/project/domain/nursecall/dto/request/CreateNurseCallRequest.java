package com.armi.project.domain.nursecall.dto.request;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateNurseCallRequest(
	@NotNull Long missionId,
	@NotBlank String priority,
	String requestText
) {
}
