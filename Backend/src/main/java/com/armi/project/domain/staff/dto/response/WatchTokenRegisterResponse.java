package com.armi.project.domain.staff.dto.response;

import io.swagger.v3.oas.annotations.media.Schema;

@Schema(description = "Watch FCM token registration response")
public record WatchTokenRegisterResponse(
	@Schema(description = "Registered staff device type", example = "GALAXY_WATCH")
	String deviceType,

	@Schema(description = "Whether registration was processed", example = "true")
	boolean registered
) {
}
