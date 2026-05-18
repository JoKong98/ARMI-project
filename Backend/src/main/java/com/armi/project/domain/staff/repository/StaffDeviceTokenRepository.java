package com.armi.project.domain.staff.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.staff.entity.StaffDeviceToken;
import com.armi.project.domain.staff.entity.StaffDeviceType;

public interface StaffDeviceTokenRepository extends JpaRepository<StaffDeviceToken, Long> {

	Optional<StaffDeviceToken> findByStaffIdAndDeviceTypeAndFcmToken(
		Long staffId,
		StaffDeviceType deviceType,
		String fcmToken
	);

	List<StaffDeviceToken> findByDeviceTypeAndActiveTrue(StaffDeviceType deviceType);
}
