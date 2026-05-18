package com.armi.project.domain.staff.entity;

import java.time.OffsetDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

@Entity
@Getter
@Table(name = "staff_device_tokens")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class StaffDeviceToken {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "staff_device_token_id")
	private Long staffDeviceTokenId;

	@Column(name = "staff_id", nullable = false)
	private Long staffId;

	@Enumerated(EnumType.STRING)
	@Column(name = "device_type", nullable = false, length = 30)
	private StaffDeviceType deviceType;

	@Column(name = "fcm_token", nullable = false, columnDefinition = "TEXT")
	private String fcmToken;

	@Column(nullable = false)
	private boolean active;

	@Column(name = "created_at", nullable = false)
	private OffsetDateTime createdAt;

	@Column(name = "updated_at", nullable = false)
	private OffsetDateTime updatedAt;

	@Column(name = "last_registered_at", nullable = false)
	private OffsetDateTime lastRegisteredAt;

	private StaffDeviceToken(Long staffId, StaffDeviceType deviceType, String fcmToken, OffsetDateTime now) {
		this.staffId = staffId;
		this.deviceType = deviceType;
		this.fcmToken = fcmToken;
		this.active = true;
		this.createdAt = now;
		this.updatedAt = now;
		this.lastRegisteredAt = now;
	}

	public static StaffDeviceToken create(Long staffId, StaffDeviceType deviceType, String fcmToken) {
		return new StaffDeviceToken(staffId, deviceType, fcmToken, OffsetDateTime.now());
	}

	public void renewRegistration() {
		OffsetDateTime now = OffsetDateTime.now();
		this.active = true;
		this.updatedAt = now;
		this.lastRegisteredAt = now;
	}

	public void replaceFcmTokenAndRenew(String fcmToken) {
		this.fcmToken = fcmToken;
		renewRegistration();
	}

	public void markInactive() {
		this.active = false;
		this.updatedAt = OffsetDateTime.now();
	}
}
