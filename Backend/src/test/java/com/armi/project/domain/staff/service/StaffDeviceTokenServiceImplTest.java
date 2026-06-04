package com.armi.project.domain.staff.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.domain.staff.entity.StaffDeviceToken;
import com.armi.project.domain.staff.entity.StaffDeviceType;
import com.armi.project.domain.staff.repository.StaffDeviceTokenRepository;

@ExtendWith(MockitoExtension.class)
class StaffDeviceTokenServiceImplTest {

	@Mock
	private StaffDeviceTokenRepository staffDeviceTokenRepository;

	@Test
	@DisplayName("STAFF watch FCM token registration creates a new row")
	void registerWatchToken_createsNewToken() {
		StaffDeviceTokenServiceImpl service = new StaffDeviceTokenServiceImpl(staffDeviceTokenRepository);
		StaffDeviceToken saved = StaffDeviceToken.create(1L, StaffDeviceType.GALAXY_WATCH, "fcm-token");
		setField(saved, "staffDeviceTokenId", 10L);
		when(staffDeviceTokenRepository.findByStaffIdAndDeviceType(
			1L,
			StaffDeviceType.GALAXY_WATCH
		)).thenReturn(Optional.empty());
		when(staffDeviceTokenRepository.save(org.mockito.ArgumentMatchers.any(StaffDeviceToken.class))).thenReturn(saved);

		StaffDeviceTokenRegistrationResult result = service.registerWatchToken(
			1L,
			StaffDeviceType.GALAXY_WATCH,
			"fcm-token"
		);

		ArgumentCaptor<StaffDeviceToken> tokenCaptor = ArgumentCaptor.forClass(StaffDeviceToken.class);
		verify(staffDeviceTokenRepository).save(tokenCaptor.capture());
		assertThat(tokenCaptor.getValue().getStaffId()).isEqualTo(1L);
		assertThat(tokenCaptor.getValue().getDeviceType()).isEqualTo(StaffDeviceType.GALAXY_WATCH);
		assertThat(tokenCaptor.getValue().getFcmToken()).isEqualTo("fcm-token");
		assertThat(tokenCaptor.getValue().isActive()).isTrue();
		assertThat(result.token().getStaffDeviceTokenId()).isEqualTo(10L);
		assertThat(result.newToken()).isTrue();
	}

	@Test
	@DisplayName("Duplicate watch FCM token registration refreshes the existing row")
	void registerWatchToken_duplicateToken_refreshesExistingToken() {
		StaffDeviceTokenServiceImpl service = new StaffDeviceTokenServiceImpl(staffDeviceTokenRepository);
		StaffDeviceToken existing = StaffDeviceToken.create(1L, StaffDeviceType.GALAXY_WATCH, "fcm-token");
		setField(existing, "staffDeviceTokenId", 10L);
		OffsetDateTime oldRegisteredAt = OffsetDateTime.parse("2026-05-17T10:00:00+09:00");
		setField(existing, "lastRegisteredAt", oldRegisteredAt);
		when(staffDeviceTokenRepository.findByStaffIdAndDeviceType(
			1L,
			StaffDeviceType.GALAXY_WATCH
		)).thenReturn(Optional.of(existing));

		StaffDeviceTokenRegistrationResult result = service.registerWatchToken(
			1L,
			StaffDeviceType.GALAXY_WATCH,
			"fcm-token"
		);

		verify(staffDeviceTokenRepository, never()).save(org.mockito.ArgumentMatchers.any());
		assertThat(result.token().getStaffDeviceTokenId()).isEqualTo(10L);
		assertThat(result.token().getFcmToken()).isEqualTo("fcm-token");
		assertThat(result.token().isActive()).isTrue();
		assertThat(result.token().getLastRegisteredAt()).isAfter(oldRegisteredAt);
		assertThat(result.newToken()).isFalse();
	}

	@Test
	@DisplayName("Same staff and device registration replaces FCM token on the existing row")
	void registerWatchToken_sameStaffAndDevice_replacesFcmToken() {
		StaffDeviceTokenServiceImpl service = new StaffDeviceTokenServiceImpl(staffDeviceTokenRepository);
		StaffDeviceToken existing = StaffDeviceToken.create(1L, StaffDeviceType.GALAXY_WATCH, "old-fcm-token");
		setField(existing, "staffDeviceTokenId", 10L);
		OffsetDateTime oldRegisteredAt = OffsetDateTime.parse("2026-05-17T10:00:00+09:00");
		setField(existing, "lastRegisteredAt", oldRegisteredAt);
		when(staffDeviceTokenRepository.findByStaffIdAndDeviceType(
			1L,
			StaffDeviceType.GALAXY_WATCH
		)).thenReturn(Optional.of(existing));

		StaffDeviceTokenRegistrationResult result = service.registerWatchToken(
			1L,
			StaffDeviceType.GALAXY_WATCH,
			"new-fcm-token"
		);

		assertThat(result.token().getStaffDeviceTokenId()).isEqualTo(10L);
		assertThat(result.token().getFcmToken()).isEqualTo("new-fcm-token");
		assertThat(result.token().isActive()).isTrue();
		assertThat(result.token().getLastRegisteredAt()).isAfter(oldRegisteredAt);
		assertThat(result.newToken()).isFalse();
		verify(staffDeviceTokenRepository, never()).save(org.mockito.ArgumentMatchers.any());
	}

	@Test
	@DisplayName("Inactive watch FCM token registration restores active state")
	void registerWatchToken_inactiveToken_restoresActiveState() {
		StaffDeviceTokenServiceImpl service = new StaffDeviceTokenServiceImpl(staffDeviceTokenRepository);
		StaffDeviceToken existing = StaffDeviceToken.create(1L, StaffDeviceType.GALAXY_WATCH, "fcm-token");
		setField(existing, "staffDeviceTokenId", 10L);
		existing.markInactive();
		OffsetDateTime oldRegisteredAt = OffsetDateTime.parse("2026-05-17T10:00:00+09:00");
		setField(existing, "lastRegisteredAt", oldRegisteredAt);
		when(staffDeviceTokenRepository.findByStaffIdAndDeviceType(
			1L,
			StaffDeviceType.GALAXY_WATCH
		)).thenReturn(Optional.of(existing));

		StaffDeviceTokenRegistrationResult result = service.registerWatchToken(
			1L,
			StaffDeviceType.GALAXY_WATCH,
			"fcm-token"
		);

		assertThat(result.token().getFcmToken()).isEqualTo("fcm-token");
		assertThat(result.token().isActive()).isTrue();
		assertThat(result.token().getLastRegisteredAt()).isAfter(oldRegisteredAt);
		assertThat(result.newToken()).isFalse();
		verify(staffDeviceTokenRepository, never()).save(org.mockito.ArgumentMatchers.any());
	}
}
