package com.armi.project.domain.staff.service;

import com.armi.project.domain.staff.entity.StaffDeviceToken;

public record StaffDeviceTokenRegistrationResult(
	StaffDeviceToken token,
	boolean newToken
) {
}
