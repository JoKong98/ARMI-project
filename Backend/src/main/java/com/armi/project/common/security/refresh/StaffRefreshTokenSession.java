package com.armi.project.common.security.refresh;

public record StaffRefreshTokenSession(
	Long staffId,
	String loginId,
	String staffRole
) {
}
