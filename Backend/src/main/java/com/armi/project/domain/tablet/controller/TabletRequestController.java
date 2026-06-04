package com.armi.project.domain.tablet.controller;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.response.ErrorResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.tablet.dto.request.PatientRequestCreateRequest;
import com.armi.project.domain.tablet.dto.request.QuickPutBackRequest;
import com.armi.project.domain.tablet.dto.request.ReturnHomeRequest;
import com.armi.project.domain.tablet.dto.response.EmergencyStopResponse;
import com.armi.project.domain.tablet.dto.response.PatientRequestCreateResponse;
import com.armi.project.domain.tablet.dto.response.QuickPutBackResponse;
import com.armi.project.domain.tablet.dto.response.ReturnHomeResponse;
import com.armi.project.domain.tablet.facade.TabletRequestFacade;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.ExampleObject;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/api/v1/tablets")
@Tag(name = "Tablet Request", description = "태블릿 환자 요청 API")
public class TabletRequestController {

	private final TabletRequestFacade tabletRequestFacade;

	@PostMapping("/{tabletId}/requests")
	@Operation(summary = "환자 요청 접수")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "201",
			description = "요청 접수 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "requestId": 7001,
					    "sessionId": 3001,
					    "chatMessageId": 11001,
					    "requestStatus": "RECEIVED",
					    "acceptedAt": "2026-04-24T10:29:10+09:00"
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "유효하지 않은 입력값 또는 입원 중이 아닌 환자",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "401",
			description = "인증 정보 없음 또는 유효하지 않은 토큰",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "요청 태블릿과 인증 토큰의 태블릿 정보 불일치",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "태블릿/병상 스테이션/환자 매핑 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "409",
			description = "처리 중인 요청 또는 미션 존재",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<PatientRequestCreateResponse>> createRequest(
		@PathVariable String tabletId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal,
		@Valid @RequestBody PatientRequestCreateRequest request
	) {
		PatientRequestCreateResponse response = tabletRequestFacade.createRequest(tabletId, request, principal);
		return ResponseEntity.status(HttpStatus.CREATED).body(ApiResponse.success(response));
	}

	@PostMapping("/{tabletId}/emergency-stop")
	@Operation(summary = "로봇 긴급 정지")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "긴급 정지 접수 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "missionId": 5008,
					    "robotId": "RB-02",
					    "missionStatus": "CANCELED",
					    "taskStatus": "SAFETY_STOP",
					    "errorCode": "ESTOP_TRIGGERED",
					    "failReason": "EMERGENCY_STOP_REQUESTED",
					    "stoppedAt": "2026-04-24T10:30:00+09:00"
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "401",
			description = "인증 정보 없음 또는 유효하지 않은 토큰",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "요청 태블릿과 인증 토큰의 태블릿 정보 불일치",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "태블릿/병상 스테이션/환자/로봇/active mission 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "503",
			description = "Control PC 긴급 정지 요청 실패",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<EmergencyStopResponse>> emergencyStop(
		@PathVariable String tabletId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		EmergencyStopResponse response = tabletRequestFacade.emergencyStop(tabletId, principal);
		return ResponseEntity.ok(ApiResponse.success(response));
	}

	@PostMapping("/{tabletId}/return-home")
	@Operation(summary = "로봇 Return Home 버튼 명령")
	public ResponseEntity<ApiResponse<ReturnHomeResponse>> returnHome(
		@PathVariable String tabletId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal,
		@RequestBody(required = false) ReturnHomeRequest request
	) {
		ReturnHomeResponse response = tabletRequestFacade.returnHome(tabletId, request, principal);
		return ResponseEntity.ok(ApiResponse.success(response));
	}

	@PostMapping("/{tabletId}/quick-actions/put-back")
	@Operation(summary = "Quick button item put-back command")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "Quick put-back command accepted",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "missionId": 5011,
					    "requestId": 7011,
					    "chatMessageId": 11011,
					    "robotId": "ROBOT-01",
					    "itemCode": "CELL_PHONE",
					    "targetItem": "cell_phone",
					    "missionStatus": "IN_PROGRESS",
					    "taskStatus": "RECEIVED",
					    "controlRequestId": "ctrl-put-back",
					    "acceptedAt": "2026-05-18T21:30:00+09:00"
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "Invalid itemCode or request body",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "Tablet token does not match requested tablet",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "Tablet, patient mapping, or robot ID not found",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "409",
			description = "Robot is not IDLE for quick put-back",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "503",
			description = "Control PC unavailable or disconnected",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<QuickPutBackResponse>> putBackQuickItem(
		@PathVariable String tabletId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal,
		@Valid @RequestBody QuickPutBackRequest request
	) {
		QuickPutBackResponse response = tabletRequestFacade.putBackQuickItem(tabletId, request, principal);
		return ResponseEntity.ok(ApiResponse.success(response));
	}
}
