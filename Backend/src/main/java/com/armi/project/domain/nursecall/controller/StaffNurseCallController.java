package com.armi.project.domain.nursecall.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import jakarta.validation.Valid;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.nursecall.dto.request.NurseCallStatusUpdateRequest;
import com.armi.project.domain.nursecall.dto.response.NurseCallListResponse;
import com.armi.project.domain.nursecall.dto.response.NurseCallStatusUpdateResponse;
import com.armi.project.domain.nursecall.facade.StaffNurseCallFacade;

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
@RequestMapping("/api/v1/staff/nurse-calls")
@Tag(name = "Staff Nurse Call", description = "의료진 간호사 호출 관리 API")
public class StaffNurseCallController {

	private final StaffNurseCallFacade staffNurseCallFacade;

	@GetMapping
	@Operation(summary = "의료진 호출 목록 조회")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "의료진 호출 목록 조회 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "summary": {
					      "all": 15,
					      "pending": 3,
					      "inProgress": 2,
					      "resolved": 10
					    },
					    "items": [
					      {
					        "nurseCallId": 9001,
					        "missionId": 5008,
					        "patientId": 101,
					        "patientName": "김수현",
					        "bedStationId": 12,
					        "roomCode": "501",
					        "bedNumber": "A",
					        "priority": "EMERGENCY",
					        "nurseCallStatus": "PENDING",
					        "requestText": "수액이 다 들어간 것 같아요, 와주세요.",
					        "createdAt": "2026-04-27T10:30:00+09:00",
					        "resolvedAt": null
					      }
					    ]
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "올바르지 않은 호출 상태 또는 우선순위 필터",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "401",
			description = "인증 정보 없음 또는 유효하지 않은 토큰",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "의료진 권한 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "요청한 리소스를 찾을 수 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<NurseCallListResponse>> getNurseCallList(
		@RequestParam(required = false) String status,
		@RequestParam(required = false) String priority,
		@RequestParam(required = false) Long patientId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		NurseCallListResponse response = staffNurseCallFacade.getNurseCallList(
			status,
			priority,
			patientId,
			principal
		);
		return ResponseEntity.ok(ApiResponse.success(response));
	}

	@PatchMapping("/{nurseCallId}/status")
	@Operation(summary = "호출 상태 변경")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "호출 상태 변경 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "nurseCallId": 9001,
					    "nurseCallStatus": "IN_PROGRESS",
					    "resolvedBy": null,
					    "resolvedAt": null
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "올바르지 않은 호출 상태",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "401",
			description = "인증 정보 없음 또는 유효하지 않은 토큰",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "의료진 권한 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "존재하지 않는 호출",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "409",
			description = "이미 완료된 호출 또는 허용되지 않는 상태 변경",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<NurseCallStatusUpdateResponse>> updateNurseCallStatus(
		@PathVariable Long nurseCallId,
		@Valid @RequestBody NurseCallStatusUpdateRequest request,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		NurseCallStatusUpdateResponse response = staffNurseCallFacade.updateNurseCallStatus(
			nurseCallId,
			request,
			principal
		);
		return ResponseEntity.ok(ApiResponse.success(response));
	}
}
