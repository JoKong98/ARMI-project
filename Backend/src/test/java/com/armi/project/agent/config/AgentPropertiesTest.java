package com.armi.project.agent.config;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class AgentPropertiesTest {

	@Test
	@DisplayName("memoryBaseUrl이 없으면 baseUrl로 대체한다")
	void memoryBaseUrlFallsBackToBaseUrl() {
		AgentProperties agentProperties = new AgentProperties(
			"http://agent.test",
			null,
			"outbound-token",
			"inbound-token",
			null,
			null,
			null
		);

		assertThat(agentProperties.memoryBaseUrl()).isEqualTo("http://agent.test");
		assertThat(agentProperties.memoryPath()).isEqualTo("/internal/api/v1/agent/memory/session");
	}

	@Test
	@DisplayName("memoryBaseUrl이 있으면 memory 전용 base URL을 사용한다")
	void memoryBaseUrlUsesDedicatedValue() {
		AgentProperties agentProperties = new AgentProperties(
			"http://agent.test",
			"http://memory-worker.test",
			"outbound-token",
			"inbound-token",
			null,
			null,
			null
		);

		assertThat(agentProperties.memoryBaseUrl()).isEqualTo("http://memory-worker.test");
	}
}
