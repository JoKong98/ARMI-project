package com.armi.project.domain.staff.dto.response;

public record StaffLoginResponse(
	String accessToken,
	String tokenType,
	long expiresIn,
	String refreshToken,
	long refreshExpiresIn,
	StaffInfo staff
) {

	public record StaffInfo(
		Long staffId,
		String loginId,
		String name,
		String role,
		String department
	) {
	}
}
