package com.armi.project.domain.session.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.session.dto.response.SessionMessagesResponse;
import com.armi.project.domain.session.facade.SessionMessagesFacade;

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
@RequestMapping("/api/v1/sessions")
@Tag(name = "Session Messages", description = "세션 대화 내역 API")
public class SessionMessagesController {

	private final SessionMessagesFacade sessionMessagesFacade;

	@GetMapping("/{sessionId}/messages")
	@Operation(summary = "세션 대화 내역 조회")
	@ApiResponses({
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "200",
			description = "세션 대화 내역 조회 성공",
			content = @Content(
				mediaType = "application/json",
				examples = @ExampleObject(value = """
					{
					  "success": true,
					  "data": {
					    "sessionId": 3001,
					    "chatMessages": [
					      {
					        "chatMessageId": 11001,
					        "requestId": 7001,
					        "speaker": "USER",
					        "text": "물 좀 가져다줘",
					        "createdAt": "2026-04-24T10:29:10+09:00"
					      },
					      {
					        "chatMessageId": 11001,
					        "requestId": 7001,
					        "speaker": "AI",
					        "text": "네, 생수를 가져다드릴게요.",
					        "createdAt": "2026-04-24T10:29:12+09:00"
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
			description = "세션 접근 권한 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "404",
			description = "세션을 찾을 수 없음",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		),
		@io.swagger.v3.oas.annotations.responses.ApiResponse(
			responseCode = "503",
			description = "대화 이력 조회 불가",
			content = @Content(mediaType = "application/json", schema = @Schema(implementation = ErrorResponse.class))
		)
	})
	public ResponseEntity<ApiResponse<SessionMessagesResponse>> getSessionMessages(
		@PathVariable Long sessionId,
		@AuthenticationPrincipal JwtAuthenticationPrincipal principal
	) {
		return ResponseEntity.ok(ApiResponse.success(sessionMessagesFacade.getSessionMessages(sessionId, principal)));
	}
}
