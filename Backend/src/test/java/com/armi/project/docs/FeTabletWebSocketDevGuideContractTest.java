package com.armi.project.docs;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class FeTabletWebSocketDevGuideContractTest {

	@Test
	@DisplayName("FE tablet WebSocket dev guide contains the current API and topic contract")
	void guide_containsTabletWebSocketDevContract() throws Exception {
		String content = Files.readString(Path.of("docs/aiden-docs/20-fe-dev-integration-guide.md"));

		assertThat(content).contains("POST /api/v1/tablets/auth/setup");
		assertThat(content).contains("Authorization: Bearer {tabletAccessToken}");
		assertThat(content).contains("/ws");
		assertThat(content).contains("/topic/tablets/TAB-001");
		assertThat(content).contains("/topic/missions/{missionId}");
		assertThat(content).contains("POST /api/v1/tablets/{tabletId}/requests");
		assertThat(content).contains("GET /api/v1/requests/{requestId}");
		assertThat(content).contains("GET /api/v1/missions/{missionId}/state");
		assertThat(content).contains("REQUEST_RECEIVED");
		assertThat(content).contains("AI_RESPONSE");
		assertThat(content).contains("CHAT_MESSAGE_CREATED");
		assertThat(content).contains("MISSION_CREATED");
		assertThat(content).contains("ERROR");
		assertThat(content).contains("<TABLET_SETUP_PASSWORD>");
		assertThat(content).doesNotContain("hospital-setup-password");
	}
}
