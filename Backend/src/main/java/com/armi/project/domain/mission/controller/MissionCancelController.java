package com.armi.project.domain.mission.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import jakarta.validation.Valid;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.response.ErrorResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.mission.dto.request.CancelMissionRequest;
import com.armi.project.domain.mission.dto.response.CancelMissionResponse;
import com.armi.project.domain.mission.facade.MissionCancelFacade;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.ExampleObject;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/api/v1/missions")
@Tag(name = "Mission Cancel", description = "미션 취소 API")
public class MissionCancelController {

	private final MissionCancelFacade missionCancelFacade;

	@PostMapping("/{missionId}/cancel")
	@Operation(summary = "미션 취소")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "미션 취소 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "missionId": 5001,
					    "requestId": 7001,
					    "sessionId": 3001,
					    "tabletId": "TAB-05",
					    "previousStatus": "IN_PROGRESS",
					    "missionStatus": "CANCELED",
					    "canceledAt": "2025-06-01T10:30:00+09:00"
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "취소할 수 없는 미션 상태",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "미션 접근 권한 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "미션을 찾을 수 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "409",
			description = "이미 종료된 미션",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<CancelMissionResponse>> cancelMission(
		@PathVariable Long missionId,
		@Valid @RequestBody(required = false) CancelMissionRequest request,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		return ResponseEntity.ok(ApiResponse.success(missionCancelFacade.cancel(missionId, request, principal)));
	}
}
