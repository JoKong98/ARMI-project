package com.armi.project.domain.staff.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.CommonErrorCode;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.staff.dto.request.WatchTokenRegisterRequest;
import com.armi.project.domain.staff.dto.response.WatchTokenRegisterResponse;
import com.armi.project.domain.staff.entity.StaffDeviceToken;
import com.armi.project.domain.staff.entity.StaffDeviceType;
import com.armi.project.domain.staff.exception.StaffErrorCode;
import com.armi.project.domain.staff.service.StaffDeviceTokenRegistrationResult;
import com.armi.project.domain.staff.service.StaffDeviceTokenService;

@ExtendWith({MockitoExtension.class, OutputCaptureExtension.class})
class StaffDeviceFacadeTest {

	@Mock
	private StaffDeviceTokenService staffDeviceTokenService;

	@Test
	@DisplayName("STAFF principal can register Galaxy Watch FCM token")
	void registerWatchToken_success() {
		StaffDeviceFacade facade = new StaffDeviceFacade(staffDeviceTokenService);
		StaffDeviceToken token = StaffDeviceToken.create(1L, StaffDeviceType.GALAXY_WATCH, "fcm-token");
		setField(token, "staffDeviceTokenId", 10L);
		when(staffDeviceTokenService.registerWatchToken(1L, StaffDeviceType.GALAXY_WATCH, "fcm-token"))
			.thenReturn(new StaffDeviceTokenRegistrationResult(token, true));

		WatchTokenRegisterResponse response = facade.registerWatchToken(
			createStaffPrincipal(1L),
			new WatchTokenRegisterRequest("GALAXY_WATCH", "fcm-token")
		);

		assertThat(response.deviceType()).isEqualTo("GALAXY_WATCH");
		assertThat(response.registered()).isTrue();
		ArgumentCaptor<StaffDeviceType> typeCaptor = ArgumentCaptor.forClass(StaffDeviceType.class);
		verify(staffDeviceTokenService).registerWatchToken(
			org.mockito.ArgumentMatchers.eq(1L),
			typeCaptor.capture(),
			org.mockito.ArgumentMatchers.eq("fcm-token")
		);
		assertThat(typeCaptor.getValue()).isEqualTo(StaffDeviceType.GALAXY_WATCH);
	}

	@Test
	@DisplayName("Watch token registration log does not expose raw FCM token")
	void registerWatchToken_logDoesNotExposeRawFcmToken(CapturedOutput output) {
		StaffDeviceFacade facade = new StaffDeviceFacade(staffDeviceTokenService);
		StaffDeviceToken token = StaffDeviceToken.create(1L, StaffDeviceType.GALAXY_WATCH, "sample-raw-fcm-token");
		setField(token, "staffDeviceTokenId", 10L);
		when(staffDeviceTokenService.registerWatchToken(1L, StaffDeviceType.GALAXY_WATCH, "sample-raw-fcm-token"))
			.thenReturn(new StaffDeviceTokenRegistrationResult(token, true));

		facade.registerWatchToken(
			createStaffPrincipal(1L),
			new WatchTokenRegisterRequest("GALAXY_WATCH", "sample-raw-fcm-token")
		);

		assertThat(output.getOut()).contains("event=WATCH_TOKEN_REGISTERED");
		assertThat(output.getOut()).doesNotContain("sample-raw-fcm-token");
	}

	@Test
	@DisplayName("Blank FCM token is rejected before service call")
	void registerWatchToken_blankFcmToken_throwsBusinessException() {
		StaffDeviceFacade facade = new StaffDeviceFacade(staffDeviceTokenService);

		assertThatThrownBy(() -> facade.registerWatchToken(
			createStaffPrincipal(1L),
			new WatchTokenRegisterRequest("GALAXY_WATCH", " ")
		))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(CommonErrorCode.INVALID_INPUT_VALUE));

		verify(staffDeviceTokenService, never()).registerWatchToken(
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any()
		);
	}

	@Test
	@DisplayName("Invalid deviceType is rejected before service call")
	void registerWatchToken_invalidDeviceType_throwsBusinessException() {
		StaffDeviceFacade facade = new StaffDeviceFacade(staffDeviceTokenService);

		assertThatThrownBy(() -> facade.registerWatchToken(
			createStaffPrincipal(1L),
			new WatchTokenRegisterRequest("APPLE_WATCH", "fcm-token")
		))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(CommonErrorCode.INVALID_INPUT_VALUE));

		verify(staffDeviceTokenService, never()).registerWatchToken(
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any()
		);
	}

	@Test
	@DisplayName("Non-STAFF principal is denied")
	void registerWatchToken_nonStaffPrincipal_throwsBusinessException() {
		StaffDeviceFacade facade = new StaffDeviceFacade(staffDeviceTokenService);
		JwtAuthenticationPrincipal principal = new JwtAuthenticationPrincipal(
			"TAB-05",
			TokenType.TABLET,
			"TAB-05",
			101L,
			12L,
			null,
			null,
			null,
			null
		);

		assertThatThrownBy(() -> facade.registerWatchToken(
			principal,
			new WatchTokenRegisterRequest("GALAXY_WATCH", "fcm-token")
		))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(StaffErrorCode.STAFF_ACCESS_DENIED));

		verify(staffDeviceTokenService, never()).registerWatchToken(
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any()
		);
	}

	@Test
	@DisplayName("STAFF principal without staffId is denied")
	void registerWatchToken_nullStaffId_throwsBusinessException() {
		StaffDeviceFacade facade = new StaffDeviceFacade(staffDeviceTokenService);

		assertThatThrownBy(() -> facade.registerWatchToken(
			createStaffPrincipal(null),
			new WatchTokenRegisterRequest("GALAXY_WATCH", "fcm-token")
		))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(StaffErrorCode.STAFF_ACCESS_DENIED));

		verify(staffDeviceTokenService, never()).registerWatchToken(
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any(),
			org.mockito.ArgumentMatchers.any()
		);
	}

	private JwtAuthenticationPrincipal createStaffPrincipal(Long staffId) {
		return new JwtAuthenticationPrincipal(
			"staff01",
			TokenType.STAFF,
			null,
			null,
			null,
			staffId,
			"staff01",
			"NURSE",
			null
		);
	}
}
