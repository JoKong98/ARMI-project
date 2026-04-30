package com.armi.project.domain.tablet.dto.response;

import io.swagger.v3.oas.annotations.media.Schema;

public record VoiceRegistrationCompleteResponse(
	@Schema(description = "Tablet identifier", example = "TAB-05")
	String tabletId,
	@Schema(description = "Patient identifier", example = "101")
	Long patientId,
	@Schema(description = "Voice registration completion flag", example = "true")
	boolean voiceRegistered,
	@Schema(description = "Current voice state", example = "IDLE")
	String voiceState
) {
}
