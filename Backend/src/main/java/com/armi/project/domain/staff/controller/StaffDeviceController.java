package com.armi.project.domain.staff.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.response.ErrorResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.staff.dto.request.WatchTokenRegisterRequest;
import com.armi.project.domain.staff.dto.response.WatchTokenRegisterResponse;
import com.armi.project.domain.staff.facade.StaffDeviceFacade;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.ExampleObject;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/api/v1/staff/devices")
@Tag(name = "Staff Devices", description = "Staff device registration API")
public class StaffDeviceController {

	private final StaffDeviceFacade staffDeviceFacade;

	@PostMapping("/watch-token")
	@Operation(
		summary = "Register watch FCM token",
		description = "Requires a STAFF bearer token. Registers or refreshes a GALAXY_WATCH FCM token.",
		requestBody = @io.swagger.v3.oas.annotations.parameters.RequestBody(
			required = true,
			content = @Content(
				mediaType = "application/json",
				schema = @Schema(implementation = WatchTokenRegisterRequest.class),
				examples = @ExampleObject(value = """
					{
					  "deviceType": "GALAXY_WATCH",
					  "fcmToken": "sample-fcm-registration-token"
					}
					""")
			)
		)
	)
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "Watch token registration succeeded",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "deviceType": "GALAXY_WATCH",
					    "registered": true
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "Invalid request body or device type",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "Staff permission is required",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<WatchTokenRegisterResponse>> registerWatchToken(
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal,
		@Valid @RequestBody WatchTokenRegisterRequest request
	) {
		return ResponseEntity.ok(ApiResponse.success(staffDeviceFacade.registerWatchToken(principal, request)));
	}
}
