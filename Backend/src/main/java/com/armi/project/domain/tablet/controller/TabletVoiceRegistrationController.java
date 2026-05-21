package com.armi.project.domain.tablet.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.tablet.dto.request.VoiceRegistrationCompleteRequest;
import com.armi.project.domain.tablet.dto.response.VoiceRegistrationCompleteResponse;
import com.armi.project.domain.tablet.facade.TabletVoiceRegistrationFacade;

import com.armi.project.common.response.ErrorResponse;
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
@RequestMapping("/api/v1/tablets")
@Tag(name = "Tablet Voice Registration", description = "Tablet voice registration API")
public class TabletVoiceRegistrationController {

	private final TabletVoiceRegistrationFacade tabletVoiceRegistrationFacade;

	@PatchMapping("/{tabletId}/voice-registration")
	@Operation(summary = "Complete patient voice registration")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "Voice registration completed",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "tabletId": "TAB-05",
					    "patientId": 101,
					    "voiceRegistered": true,
					    "voiceState": "IDLE"
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "voiceRegistered is false or missing",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "401",
			description = "Authentication is missing or invalid",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "Authenticated tablet does not match path tabletId",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "Tablet or patient mapping not found",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "409",
			description = "Voice is already registered",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<VoiceRegistrationCompleteResponse>> completeVoiceRegistration(
		@PathVariable String tabletId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal,
		@Valid @RequestBody VoiceRegistrationCompleteRequest request
	) {
		return ResponseEntity.ok(ApiResponse.success(
			tabletVoiceRegistrationFacade.completeVoiceRegistration(tabletId, principal)
		));
	}
}
