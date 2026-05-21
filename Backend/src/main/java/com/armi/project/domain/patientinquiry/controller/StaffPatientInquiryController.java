package com.armi.project.domain.patientinquiry.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;

import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.patientinquiry.dto.request.PatientInquiryMemoUpdateRequest;
import com.armi.project.domain.patientinquiry.dto.request.PatientInquiryStatusUpdateRequest;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListResponse;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryMemoUpdateResponse;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryStatusUpdateResponse;
import com.armi.project.domain.patientinquiry.facade.StaffPatientInquiryFacade;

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
@RequestMapping("/api/v1/staff/inquiries")
@Tag(name = "Staff Patient Inquiry", description = "의료진 환자 문의 관리 API")
public class StaffPatientInquiryController {

	private final StaffPatientInquiryFacade staffPatientInquiryFacade;

	@GetMapping
	@Operation(summary = "의료진 문의 목록 조회")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "의료진 문의 목록 조회 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "items": [
					      {
					        "patientInquiryId": 3001,
					        "missionId": 5102,
					        "patientId": 101,
					        "patientName": "김수현",
					        "bedStationId": 12,
					        "roomCode": "501",
					        "bedNumber": "A",
					        "content": "오른쪽 어깨 통증",
					        "memoText": "회진 시 확인 필요",
					        "category": "SYMPTOM_REPORT",
					        "inquiryStatus": "PENDING",
					        "createdAt": "2026-04-27T10:20:00+09:00",
					        "resolvedBy": null,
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
			description = "올바르지 않은 문의 상태 또는 분류 필터",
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
		)
	})
	public ResponseEntity<ApiResponse<PatientInquiryListResponse>> getPatientInquiryList(
		@RequestParam(required = false) String status,
		@RequestParam(required = false) String category,
		@RequestParam(required = false) Long patientId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		PatientInquiryListResponse response = staffPatientInquiryFacade.getPatientInquiryList(
			status,
			category,
			patientId,
			principal
		);
		return ResponseEntity.ok(ApiResponse.success(response));
	}

	@PatchMapping("/{patientInquiryId}/status")
	@Operation(summary = "문의 상태 변경")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "문의 상태 변경 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "patientInquiryId": 3001,
					    "inquiryStatus": "CHECKED",
					    "resolvedBy": null,
					    "resolvedAt": null
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "올바르지 않은 문의 상태",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "의료진 권한 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "존재하지 않는 문의",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "409",
			description = "이미 완료된 문의 또는 허용되지 않는 상태 변경",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<PatientInquiryStatusUpdateResponse>> updatePatientInquiryStatus(
		@PathVariable Long patientInquiryId,
		@Valid @RequestBody PatientInquiryStatusUpdateRequest request,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		PatientInquiryStatusUpdateResponse response = staffPatientInquiryFacade.updatePatientInquiryStatus(
			patientInquiryId,
			request,
			principal
		);
		return ResponseEntity.ok(ApiResponse.success(response));
	}

	@PatchMapping("/{patientInquiryId}/memo")
	@Operation(summary = "문의 메모 저장")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "문의 메모 저장 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "patientInquiryId": 3001,
					    "memoText": "회진 시 확인 필요"
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "메모 길이 초과",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "403",
			description = "의료진 권한 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "존재하지 않는 문의",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<PatientInquiryMemoUpdateResponse>> updatePatientInquiryMemo(
		@PathVariable Long patientInquiryId,
		@Valid @RequestBody PatientInquiryMemoUpdateRequest request,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		PatientInquiryMemoUpdateResponse response = staffPatientInquiryFacade.updatePatientInquiryMemo(
			patientInquiryId,
			request,
			principal
		);
		return ResponseEntity.ok(ApiResponse.success(response));
	}
}
