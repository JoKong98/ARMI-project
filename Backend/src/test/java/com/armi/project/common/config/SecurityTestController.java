package com.armi.project.common.config;

import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Profile("test")
@RestController
public class SecurityTestController {

	@GetMapping("/test/public")
	public String publicEndpoint() {
		return "public";
	}

	@GetMapping("/test/protected")
	public String protectedEndpoint() {
		return "protected";
	}

	@GetMapping("/api/v1/tablets/test")
	public String tabletEndpoint() {
		return "tablet";
	}

	@GetMapping("/api/v1/staff/test")
	public String staffEndpoint() {
		return "staff";
	}

	@GetMapping("/internal/api/v1/agent-tools/test")
	public String agentToolEndpoint() {
		return "agent-tool";
	}
}
