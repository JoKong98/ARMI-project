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
import com.armi.project.domain.staff.dto.request.StaffLoginRequest;
import com.armi.project.domain.staff.dto.request.StaffLogoutRequest;
import com.armi.project.domain.staff.dto.request.StaffRefreshRequest;
import com.armi.project.domain.staff.dto.response.StaffLoginResponse;
import com.armi.project.domain.staff.dto.response.StaffLogoutResponse;
import com.armi.project.domain.staff.facade.StaffAuthFacade;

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
@RequestMapping("/api/v1/staff/auth")
@Tag(name = "Staff Auth", description = "Staff authentication API")
public class StaffAuthController {

	private final StaffAuthFacade staffAuthFacade;

	@PostMapping("/login")
	@Operation(summary = "Staff login", description = "Validates loginId/password and issues staff access/refresh tokens.")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "Login succeeded",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "accessToken": "eyJhbGciOiJIUzI1NiJ9...",
					    "tokenType": "Bearer",
					    "expiresIn": 86400,
					    "refreshToken": "r4nd0m-refresh-token",
					    "refreshExpiresIn": 604800,
					    "staff": {
					      "staffId": 1,
					      "loginId": "staff01",
					      "name": "Kim Nurse",
					      "role": "NURSE",
					      "department": "WARD"
					    }
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "Invalid request body",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "401",
			description = "Invalid login ID or password",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<StaffLoginResponse>> login(@Valid @RequestBody StaffLoginRequest request) {
		return ResponseEntity.ok(ApiResponse.success(staffAuthFacade.login(request)));
	}

	@PostMapping("/refresh")
	@Operation(summary = "Refresh staff token", description = "Rotates refresh token and issues a new staff access token.")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "Refresh succeeded",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "accessToken": "eyJhbGciOiJIUzI1NiJ9...",
					    "tokenType": "Bearer",
					    "expiresIn": 86400,
					    "refreshToken": "new-refresh-token",
					    "refreshExpiresIn": 604800,
					    "staff": {
					      "staffId": 1,
					      "loginId": "staff01",
					      "name": "Kim Nurse",
					      "role": "NURSE",
					      "department": "WARD"
					    }
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "Invalid request body",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "401",
			description = "Refresh token is missing, expired, or invalid",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<StaffLoginResponse>> refresh(@Valid @RequestBody StaffRefreshRequest request) {
		return ResponseEntity.ok(ApiResponse.success(staffAuthFacade.refresh(request)));
	}

	@PostMapping("/logout")
	@Operation(summary = "Staff logout", description = "Blacklists current access token and deletes refresh token.")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "Logout succeeded",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "loggedOut": true
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "Refresh token is missing",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "401",
			description = "Authentication is missing or invalid",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "Staff permission is required",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<StaffLogoutResponse>> logout(
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal,
		@Valid @RequestBody StaffLogoutRequest request
	) {
		return ResponseEntity.ok(ApiResponse.success(staffAuthFacade.logout(principal, request)));
	}
}
