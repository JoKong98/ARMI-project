package com.armi.project.domain.tablet.dto.request;

import com.armi.project.domain.mission.entity.InputType;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record PatientRequestCreateRequest(

	@NotNull
	@Schema(description = "입력 유형", example = "VOICE")
	InputType inputType,

	@NotBlank
	@Schema(description = "사용자 발화 텍스트", example = "물 좀 가져다줘")
	String utterance,

	@Schema(description = "빠른 버튼 코드 (DB 미저장, Agent payload 전달용)", example = "WATER")
	String quickActionCode
) {
}
