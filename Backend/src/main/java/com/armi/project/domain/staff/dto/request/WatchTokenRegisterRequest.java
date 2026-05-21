package com.armi.project.domain.staff.dto.request;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;

@Schema(description = "Watch FCM token registration request")
public record WatchTokenRegisterRequest(
	@Schema(description = "Staff device type", example = "GALAXY_WATCH")
	String deviceType,

	@Schema(description = "Firebase FCM registration token issued by the staff watch app", example = "sample-fcm-registration-token")
	@NotBlank String fcmToken
) {
}
