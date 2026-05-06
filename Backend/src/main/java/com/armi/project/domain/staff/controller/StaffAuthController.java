package com.armi.project.domain.staff.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.staff.dto.request.StaffLoginRequest;
import com.armi.project.domain.staff.dto.request.StaffLogoutRequest;
import com.armi.project.domain.staff.dto.request.StaffRefreshRequest;
import com.armi.project.domain.staff.dto.response.StaffLoginResponse;
import com.armi.project.domain.staff.dto.response.StaffLogoutResponse;
import com.armi.project.domain.staff.facade.StaffAuthFacade;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/api/v1/staff/auth")
@Tag(name = "Staff Auth", description = "의료진 인증 API")
public class StaffAuthController {

	private final StaffAuthFacade staffAuthFacade;

	@PostMapping("/login")
	@Operation(summary = "의료진 로그인", description = "loginId와 password를 검증하고 의료진용 JWT를 발급합니다.")
	public ResponseEntity<ApiResponse<StaffLoginResponse>> login(@Valid @RequestBody StaffLoginRequest request) {
		return ResponseEntity.ok(ApiResponse.success(staffAuthFacade.login(request)));
	}

	@PostMapping("/refresh")
	@Operation(summary = "의료진 토큰 재발급", description = "refresh token을 검증하고 의료진용 JWT를 재발급합니다.")
	public ResponseEntity<ApiResponse<StaffLoginResponse>> refresh(@Valid @RequestBody StaffRefreshRequest request) {
		return ResponseEntity.ok(ApiResponse.success(staffAuthFacade.refresh(request)));
	}

	@PostMapping("/logout")
	@Operation(summary = "의료진 로그아웃", description = "의료진 access token을 무효화하고 refresh token을 폐기합니다.")
	public ResponseEntity<ApiResponse<StaffLogoutResponse>> logout(
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal,
		@RequestBody(required = false) StaffLogoutRequest request
	) {
		return ResponseEntity.ok(ApiResponse.success(staffAuthFacade.logout(principal, request)));
	}
}
