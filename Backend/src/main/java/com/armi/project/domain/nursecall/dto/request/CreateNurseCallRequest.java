package com.armi.project.domain.nursecall.dto.request;

import jakarta.validation.constraints.NotBlank;

public record CreateNurseCallRequest(
	Long missionId,
	@NotBlank String priority,
	String requestText
) {
}
