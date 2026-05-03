package com.armi.project.domain.mission.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.mission.dto.response.MissionStateResponse;
import com.armi.project.domain.mission.facade.MissionStateFacade;

import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/api/v1/missions")
public class MissionStateController {

	private final MissionStateFacade missionStateFacade;

	@GetMapping("/{missionId}/state")
	public ResponseEntity<ApiResponse<MissionStateResponse>> getMissionState(
		@PathVariable Long missionId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		return ResponseEntity.ok(ApiResponse.success(missionStateFacade.getMissionState(missionId, principal)));
	}
}
