package com.armi.project.domain.staff.dto.response;

import io.swagger.v3.oas.annotations.media.Schema;

@Schema(description = "Staff token response")
public record StaffLoginResponse(
	@Schema(description = "Staff access token", example = "eyJhbGciOiJIUzI1NiJ9...")
	String accessToken,

	@Schema(description = "Token type", example = "Bearer")
	String tokenType,

	@Schema(description = "Access token expiration in seconds", example = "86400")
	long expiresIn,

	@Schema(description = "Staff refresh token", example = "r4nd0m-refresh-token")
	String refreshToken,

	@Schema(description = "Refresh token expiration in seconds", example = "604800")
	long refreshExpiresIn,

	@Schema(description = "Authenticated staff information")
	StaffInfo staff
) {

	@Schema(description = "Staff information")
	public record StaffInfo(
		@Schema(description = "Staff ID", example = "1")
		Long staffId,

		@Schema(description = "Staff login ID", example = "staff01")
		String loginId,

		@Schema(description = "Staff name", example = "Kim Nurse")
		String name,

		@Schema(description = "Staff role", example = "NURSE")
		String role,

		@Schema(description = "Staff department", example = "WARD")
		String department
	) {
	}
}
