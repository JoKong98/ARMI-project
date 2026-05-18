package com.armi.project.domain.staff.service;

import com.armi.project.domain.staff.entity.StaffDeviceType;

public interface StaffDeviceTokenService {

	StaffDeviceTokenRegistrationResult registerWatchToken(
		Long staffId,
		StaffDeviceType deviceType,
		String fcmToken
	);
}
