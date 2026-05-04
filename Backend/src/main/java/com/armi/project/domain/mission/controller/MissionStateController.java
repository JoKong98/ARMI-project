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
@RequestMapping("/api/v1/missions")
@Tag(name = "Mission State", description = "미션 실시간 상태 조회 API")
public class MissionStateController {

	private final MissionStateFacade missionStateFacade;

	@GetMapping("/{missionId}/state")
	@Operation(summary = "미션 실시간 상태 조회")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "미션 실시간 상태 조회 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "missionId": 5001,
					    "requestId": 7001,
					    "sessionId": 3001,
					    "patientId": 101,
					    "tabletId": "TAB-05",
					    "bedStationId": 12,
					    "robotId": "ROBOT-01",
					    "taskType": "ROBOT_ACTION",
					    "intent": "DELIVER_OBJECT",
					    "missionStatus": "IN_PROGRESS",
					    "taskStatus": "DELIVERING",
					    "requestedTarget": "핸드폰",
					    "currentStep": "MOVING",
					    "progressPercent": 70,
					    "etaSeconds": 41,
					    "stepList": [
					      {
					        "code": "RECEIVED",
					        "label": "요청 확인",
					        "done": true,
					        "active": false
					      },
					      {
					        "code": "SEARCHING",
					        "label": "물건 찾는 중",
					        "done": true,
					        "active": false
					      },
					      {
					        "code": "MOVING",
					        "label": "이동 중",
					        "done": false,
					        "active": true
					      }
					    ],
					    "message": "로봇이 요청한 물건을 전달 중입니다.",
					    "failReason": null,
					    "errorCode": null,
					    "retryCount": 0,
					    "robotAvailable": true,
					    "nurseCallEnabled": true,
					    "emergencyStopEnabled": true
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
			description = "미션 접근 권한 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "미션을 찾을 수 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "410",
			description = "미션 상태 만료",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "503",
			description = "미션 상태 조회 불가",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<MissionStateResponse>> getMissionState(
		@PathVariable Long missionId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		return ResponseEntity.ok(ApiResponse.success(missionStateFacade.getMissionState(missionId, principal)));
	}
}
