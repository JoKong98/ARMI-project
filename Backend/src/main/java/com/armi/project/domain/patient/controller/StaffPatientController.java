package com.armi.project.domain.patient.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.response.ErrorResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.patient.dto.response.PatientListResponse;
import com.armi.project.domain.patient.facade.StaffPatientFacade;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.ExampleObject;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/api/v1/staff/patients")
@Tag(name = "Staff Patient", description = "의료진 환자 조회 API")
public class StaffPatientController {

	private final StaffPatientFacade staffPatientFacade;

	@GetMapping
	@Operation(summary = "입원 환자 목록 조회", description = "현재 입원 중인 환자 목록을 조회합니다. 이름으로 검색할 수 있습니다.")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "환자 목록 조회 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "items": [
					      {
					        "patientId": 1,
					        "name": "홍길동",
					        "age": 45,
					        "sex": "MALE",
					        "patientStatus": "ADMITTED",
					        "bedStationId": 12,
					        "roomCode": "501",
					        "bedNumber": "A"
					      }
					    ]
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
			description = "의료진 권한 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<PatientListResponse>> getPatientList(
		@RequestParam(required = false) String name,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		PatientListResponse response = staffPatientFacade.getPatientList(name, principal);
		return ResponseEntity.ok(ApiResponse.success(response));
	}
}
