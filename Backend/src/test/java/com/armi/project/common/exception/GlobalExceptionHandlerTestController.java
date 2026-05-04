package com.armi.project.common.exception;

import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@Profile("test")
@RestController
@RequestMapping("/test/handler")
public class GlobalExceptionHandlerTestController {

	@GetMapping("/business-error")
	public void businessError() {
		throw new BusinessException(SecurityErrorCode.FORBIDDEN);
	}

	@PostMapping("/validation")
	public void validation(@Valid @RequestBody ValidationRequest request) {
	}

	@GetMapping("/server-error")
	public void serverError() {
		throw new RuntimeException("unexpected error");
	}

	@GetMapping("/agent-invalid-token")
	public void agentInvalidToken() {
		throw new AgentClientException(
			AgentClientFailureType.INVALID_INTERNAL_TOKEN,
			"Agent 내부 인증 토큰이 유효하지 않습니다."
		);
	}

	@GetMapping("/agent-plan-rejected")
	public void agentPlanRejected() {
		throw new AgentClientException(
			AgentClientFailureType.PLAN_REQUEST_FAILED,
			"Agent Plan 요청이 거부되었습니다."
		);
	}

	@GetMapping("/agent-invalid-response")
	public void agentInvalidResponse() {
		throw new AgentClientException(
			AgentClientFailureType.INVALID_RESPONSE,
			"Agent Plan 응답 스키마가 올바르지 않습니다."
		);
	}

	@GetMapping("/agent-unavailable")
	public void agentUnavailable() {
		throw new AgentClientException(
			AgentClientFailureType.AGENT_UNAVAILABLE,
			"Agent Plan 처리 중 Agent 장애가 발생했습니다."
		);
	}

	@GetMapping("/agent-timeout")
	public void agentTimeout() {
		throw new AgentClientException(
			AgentClientFailureType.AGENT_TIMEOUT,
			"Agent Plan 호출 시간이 초과되었습니다."
		);
	}

	@GetMapping("/agent-connection-failed")
	public void agentConnectionFailed() {
		throw new AgentClientException(
			AgentClientFailureType.CONNECTION_FAILED,
			"Agent 서버에 연결할 수 없습니다."
		);
	}

	public record ValidationRequest(
		@NotBlank(message = "이름은 필수입니다.") String name,
		@NotBlank(message = "이메일은 필수입니다.") String email
	) {
	}
}
