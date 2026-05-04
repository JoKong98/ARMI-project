package com.armi.project.domain.tablet.dto.request;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotNull;

public record VoiceRegistrationCompleteRequest(
	@NotNull
	@AssertTrue
	@Schema(description = "Voice registration completion flag. Only true is allowed.", example = "true")
	Boolean voiceRegistered
) {
}
