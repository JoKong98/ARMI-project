package com.armi.project.domain.staff.facade;

import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.domain.staff.converter.StaffAuthConverter;
import com.armi.project.domain.staff.dto.request.StaffLoginRequest;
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

		return staffAuthConverter.toLoginResponse(staff, accessToken, jwtProvider.getStaffExpirationSeconds());
	}

	public StaffLogoutResponse logout() {
		return staffAuthConverter.toLogoutResponse();
	}
}
