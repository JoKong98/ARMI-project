package com.armi.project.domain.tablet.controller;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.domain.tablet.dto.request.TabletSetupRequest;
import com.armi.project.domain.tablet.dto.response.TabletSetupResponse;
import com.armi.project.domain.tablet.facade.TabletAuthFacade;
import com.armi.project.common.response.ErrorResponse;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.ExampleObject;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequiredArgsConstructor
@RequestMapping("/api/v1/tablets/auth")
@Tag(name = "Tablet Auth", description = "태블릿 인증 API")
public class TabletAuthController {

	private final TabletAuthFacade tabletAuthFacade;

	@PostMapping("/setup")
	@Operation(
		summary = "태블릿 초기 설정",
		description = "태블릿 ID와 setup password를 검증하고 환자/병상 컨텍스트가 포함된 태블릿 JWT를 발급합니다."
	)
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "태블릿 초기 설정 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "tabletId": "TAB-001",
					    "patientId": 1,
					    "bedStationId": 10,
					    "robotId": "ROB-001",
					    "accessToken": "eyJhbGciOiJIUzI1NiJ9...",
					    "tokenType": "Bearer",
					    "expiresIn": 86400
					  }
					}
					""")
			)
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "400",
			description = "잘못된 요청 또는 유효하지 않은 setup password",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "태블릿, 병상 스테이션 또는 환자 매핑을 찾을 수 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<TabletSetupResponse>> setup(@Valid @RequestBody TabletSetupRequest request) {
		return ResponseEntity.ok(ApiResponse.success(tabletAuthFacade.setupTablet(request)));
	}
}
