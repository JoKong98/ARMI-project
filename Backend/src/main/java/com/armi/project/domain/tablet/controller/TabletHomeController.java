package com.armi.project.domain.tablet.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.tablet.dto.response.TabletHomeResponse;
import com.armi.project.domain.tablet.facade.TabletHomeFacade;

import com.armi.project.common.response.ErrorResponse;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.ExampleObject;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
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
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "환자 홈 화면 초기 조회 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "patientId": 101,
					    "patientName": "김범석",
					    "bedStationId": 12,
					    "tabletId": "TAB-05",
					    "roomCode": "301",
					    "bedNumber": "1",
					    "robotId": "RB-02",
					    "robotStatus": "ACTIVE",
					    "robotAvailable": true,
					    "voiceRegistered": false,
					    "voiceState": "IDLE",
					    "hasActiveSession": false,
					    "hasActiveMission": false,
					    "hasActiveNurseCall": false
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "401",
			description = "인증 정보가 없거나 유효하지 않은 토큰",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "요청 태블릿과 인증 토큰의 태블릿 정보가 일치하지 않음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "태블릿, 병상 스테이션 또는 환자 매핑을 찾을 수 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<TabletHomeResponse>> getHome(
		@PathVariable String tabletId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		return ResponseEntity.ok(ApiResponse.success(tabletHomeFacade.getHomeSnapshot(tabletId, principal)));
	}
}
