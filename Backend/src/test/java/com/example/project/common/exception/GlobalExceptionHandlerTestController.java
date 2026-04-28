package com.example.project.common.exception;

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

	public record ValidationRequest(
		@NotBlank(message = "이름은 필수입니다.") String name,
		@NotBlank(message = "이메일은 필수입니다.") String email
	) {
	}
}
