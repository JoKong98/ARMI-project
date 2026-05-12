package com.armi.project.domain.staff.facade;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.blacklist.StaffTokenBlacklistStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.common.security.refresh.StaffRefreshTokenGenerator;
import com.armi.project.common.security.refresh.StaffRefreshTokenSession;
import com.armi.project.common.security.refresh.StaffRefreshTokenStore;
import com.armi.project.domain.staff.converter.StaffAuthConverter;
import com.armi.project.domain.staff.dto.request.StaffLoginRequest;
import com.armi.project.domain.staff.dto.request.StaffLogoutRequest;
import com.armi.project.domain.staff.dto.request.StaffRefreshRequest;
import com.armi.project.domain.staff.dto.response.StaffLoginResponse;
import com.armi.project.domain.staff.dto.response.StaffLogoutResponse;
import com.armi.project.domain.staff.entity.Staff;
import com.armi.project.domain.staff.exception.StaffErrorCode;
import com.armi.project.domain.staff.service.StaffService;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class StaffAuthFacade {

	private final StaffService staffService;
	private final PasswordEncoder passwordEncoder;
	private final JwtProvider jwtProvider;
	private final StaffAuthConverter staffAuthConverter;
	private final ObjectProvider<StaffTokenBlacklistStore> blacklistStoreProvider;
	private final StaffRefreshTokenStore refreshTokenStore;
	private final StaffRefreshTokenGenerator refreshTokenGenerator;

	public StaffLoginResponse login(StaffLoginRequest request) {
		Staff staff = staffService.getByLoginId(request.loginId());

		if (!passwordEncoder.matches(request.password(), staff.getPasswordHash())) {
			throw new BusinessException(StaffErrorCode.INVALID_CREDENTIALS);
		}

		String accessToken = jwtProvider.issueStaffToken(
			staff.getStaffId(),
			staff.getLoginId(),
			staff.getRole().name()
		);

		return issueTokenResponse(staff, accessToken);
	}

	public StaffLoginResponse refresh(StaffRefreshRequest request) {
		StaffRefreshTokenSession session = refreshTokenStore.consume(request.refreshToken())
			.orElseThrow(() -> new BusinessException(StaffErrorCode.INVALID_REFRESH_TOKEN));

		Staff staff = staffService.getByLoginId(session.loginId());
		String accessToken = jwtProvider.issueStaffToken(
			staff.getStaffId(),
			staff.getLoginId(),
			staff.getRole().name()
		);

		return issueTokenResponse(staff, accessToken);
	}

	private StaffLoginResponse issueTokenResponse(Staff staff, String accessToken) {
		String refreshToken = refreshTokenGenerator.generate();
		long refreshExpiresIn = jwtProvider.getStaffRefreshExpirationSeconds();
		refreshTokenStore.save(
			refreshToken,
			new StaffRefreshTokenSession(staff.getStaffId(), staff.getLoginId(), staff.getRole().name()),
			refreshExpiresIn
		);

		return staffAuthConverter.toLoginResponse(
			staff,
			accessToken,
			jwtProvider.getStaffExpirationSeconds(),
			refreshToken,
			refreshExpiresIn
		);
	}

	public StaffLogoutResponse logout(JwtAuthenticationPrincipal principal, StaffLogoutRequest request) {
		StaffTokenBlacklistStore blacklistStore = blacklistStoreProvider.getIfAvailable();
		if (blacklistStore != null && principal.jti() != null) {
			long remainingSeconds = principal.getRemainingSeconds();
			if (remainingSeconds > 0) {
				blacklistStore.add(principal.jti(), remainingSeconds);
			}
		}
		deleteRefreshToken(request);
		return staffAuthConverter.toLogoutResponse();
	}

	private void deleteRefreshToken(StaffLogoutRequest request) {
		refreshTokenStore.delete(request.refreshToken());
	}
}
