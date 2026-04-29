package com.armi.project.domain.tablet.controller;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.domain.tablet.dto.request.TabletSetupRequest;
import com.armi.project.domain.tablet.dto.response.TabletSetupResponse;
import com.armi.project.domain.tablet.facade.TabletAuthFacade;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequiredArgsConstructor
@RequestMapping("/api/v1/tablets/auth")
public class TabletAuthController {

	private final TabletAuthFacade tabletAuthFacade;

	@PostMapping("/setup")
	public ResponseEntity<ApiResponse<TabletSetupResponse>> setup(@Valid @RequestBody TabletSetupRequest request) {
		return ResponseEntity.ok(ApiResponse.success(tabletAuthFacade.setupTablet(request)));
	}
}
