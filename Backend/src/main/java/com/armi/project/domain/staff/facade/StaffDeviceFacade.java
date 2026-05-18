package com.armi.project.domain.staff.facade;

import org.springframework.stereotype.Component;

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

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Component
@RequiredArgsConstructor
@Slf4j
public class StaffDeviceFacade {

	private final StaffDeviceTokenService staffDeviceTokenService;

	public WatchTokenRegisterResponse registerWatchToken(
		JwtAuthenticationPrincipal principal,
		WatchTokenRegisterRequest request
	) {
		Long staffId = validateStaffAccess(principal);
		StaffDeviceType deviceType = parseDeviceType(request);
		String fcmToken = validateFcmToken(request);

		StaffDeviceTokenRegistrationResult result = staffDeviceTokenService.registerWatchToken(
			staffId,
			deviceType,
			fcmToken
		);
		StaffDeviceToken token = result.token();
		log.info(
			"event=WATCH_TOKEN_REGISTERED staffId={} deviceType={} tokenId={} newToken={}",
			staffId,
			deviceType,
			token.getStaffDeviceTokenId(),
			result.newToken()
		);

		return new WatchTokenRegisterResponse(deviceType.name(), true);
	}

	private Long validateStaffAccess(JwtAuthenticationPrincipal principal) {
		if (principal == null || principal.tokenType() != TokenType.STAFF || principal.staffId() == null) {
			throw new BusinessException(StaffErrorCode.STAFF_ACCESS_DENIED);
		}
		return principal.staffId();
	}

	private StaffDeviceType parseDeviceType(WatchTokenRegisterRequest request) {
		if (request == null || request.deviceType() == null || request.deviceType().isBlank()) {
			throw new BusinessException(CommonErrorCode.INVALID_INPUT_VALUE);
		}
		try {
			return StaffDeviceType.valueOf(request.deviceType());
		} catch (IllegalArgumentException e) {
			throw new BusinessException(CommonErrorCode.INVALID_INPUT_VALUE);
		}
	}

	private String validateFcmToken(WatchTokenRegisterRequest request) {
		if (request == null || request.fcmToken() == null || request.fcmToken().isBlank()) {
			throw new BusinessException(CommonErrorCode.INVALID_INPUT_VALUE);
		}
		return request.fcmToken();
	}
}
