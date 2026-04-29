package com.armi.project.common.config;

import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@Profile("test")
@RestController
@RequestMapping("/test")
public class SecurityTestController {

	@GetMapping("/public")
	public String publicEndpoint() {
		return "public";
	}

	@GetMapping("/protected")
	public String protectedEndpoint() {
		return "protected";
	}

	@GetMapping("/tablet")
	public String tabletEndpoint() {
		return "tablet";
	}

	@GetMapping("/staff")
	public String staffEndpoint() {
		return "staff";
	}
}
