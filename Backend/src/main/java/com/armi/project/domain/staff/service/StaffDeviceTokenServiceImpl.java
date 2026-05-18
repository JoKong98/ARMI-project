package com.armi.project.domain.staff.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.domain.staff.entity.StaffDeviceToken;
import com.armi.project.domain.staff.entity.StaffDeviceType;
import com.armi.project.domain.staff.repository.StaffDeviceTokenRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class StaffDeviceTokenServiceImpl implements StaffDeviceTokenService {

	private final StaffDeviceTokenRepository staffDeviceTokenRepository;

	@Override
	@Transactional
	public StaffDeviceTokenRegistrationResult registerWatchToken(
		Long staffId,
		StaffDeviceType deviceType,
		String fcmToken
	) {
		return staffDeviceTokenRepository.findByStaffIdAndDeviceTypeAndFcmToken(staffId, deviceType, fcmToken)
			.map(this::renew)
			.orElseGet(() -> create(staffId, deviceType, fcmToken));
	}

	private StaffDeviceTokenRegistrationResult renew(StaffDeviceToken token) {
		token.renewRegistration();
		return new StaffDeviceTokenRegistrationResult(token, false);
	}

	private StaffDeviceTokenRegistrationResult create(Long staffId, StaffDeviceType deviceType, String fcmToken) {
		StaffDeviceToken token = staffDeviceTokenRepository.save(
			StaffDeviceToken.create(staffId, deviceType, fcmToken)
		);
		return new StaffDeviceTokenRegistrationResult(token, true);
	}
}
