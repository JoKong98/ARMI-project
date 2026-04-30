package com.armi.project.domain.tablet.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.domain.tablet.dto.response.TabletHomeResponse;
import com.armi.project.domain.tablet.facade.TabletHomeFacade;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/api/v1/tablets")
@Tag(name = "Tablet Home", description = "태블릿 홈 화면 API")
public class TabletHomeController {

	private final TabletHomeFacade tabletHomeFacade;

	@GetMapping("/{tabletId}/home")
	@Operation(summary = "환자 홈 화면 초기 조회")
	public ResponseEntity<ApiResponse<TabletHomeResponse>> getHome(@PathVariable String tabletId) {
		return ResponseEntity.ok(ApiResponse.success(tabletHomeFacade.getHomeSnapshot(tabletId)));
	}
}
