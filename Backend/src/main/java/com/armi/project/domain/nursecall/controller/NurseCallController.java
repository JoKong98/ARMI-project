package com.armi.project.domain.nursecall.controller;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import jakarta.validation.Valid;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.nursecall.dto.request.CreateNurseCallRequest;
import com.armi.project.domain.nursecall.dto.response.CreateNurseCallResponse;
import com.armi.project.domain.nursecall.facade.NurseCallFacade;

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
@Tag(name = "Nurse Call", description = "환자 간호사 호출 API")
public class NurseCallController {

	private final NurseCallFacade nurseCallFacade;

	@PostMapping("/{tabletId}/nurse-calls")
	@Operation(summary = "환자 간호사 호출 생성")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "201",
			description = "간호사 호출 생성 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "nurseCallId": 9001,
					    "missionId": 5008,
					    "requestId": 7003,
					    "sessionId": 3001,
					    "nurseCallStatus": "PENDING",
					    "priority": "EMERGENCY",
					    "createdAt": "2026-04-24T10:30:00+09:00",
					    "cancelEnabled": true
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "호출 우선순위 또는 요청 형식이 올바르지 않음",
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
			description = "태블릿, 활성 세션 또는 미션을 찾을 수 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "409",
			description = "이미 진행 중인 간호사 호출 존재",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<CreateNurseCallResponse>> createNurseCall(
		@PathVariable String tabletId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal,
		@Valid @RequestBody CreateNurseCallRequest request
	) {
		CreateNurseCallResponse response = nurseCallFacade.createNurseCall(tabletId, request, principal);
		return ResponseEntity.status(HttpStatus.CREATED).body(ApiResponse.success(response));
	}
}
