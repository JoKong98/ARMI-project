package com.armi.project.common.config;

import java.util.ArrayList;
import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import io.swagger.v3.oas.models.Components;
import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.security.SecurityRequirement;
import io.swagger.v3.oas.models.security.SecurityScheme;
import io.swagger.v3.oas.models.servers.Server;

@Configuration
public class SwaggerConfig {

	@Value("${app.swagger.local-url}")
	private String localUrl;

	@Value("${app.swagger.prod-url:}")
	private String prodUrl;

	@Bean
	public OpenAPI openAPI() {
		List<Server> servers = new ArrayList<>();
		servers.add(new Server().url(localUrl).description("Local"));

		if (!prodUrl.isBlank()) {
			servers.add(new Server().url(prodUrl).description("Production"));
		}

		return new OpenAPI()
			.servers(servers)
			.components(new Components()
				.addSecuritySchemes("bearerAuth", new SecurityScheme()
					.type(SecurityScheme.Type.HTTP)
					.scheme("bearer")
					.bearerFormat("JWT")))
			.addSecurityItem(new SecurityRequirement().addList("bearerAuth"));
	}
}
