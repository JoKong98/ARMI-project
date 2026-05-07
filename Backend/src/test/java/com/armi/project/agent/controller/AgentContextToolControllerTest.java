package com.armi.project.agent.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.time.OffsetDateTime;
import java.util.List;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import com.armi.project.agent.dto.response.AgentContextToolResponse;
import com.armi.project.agent.dto.response.AgentContextToolResponse.ActiveMissionContext;
import com.armi.project.agent.dto.response.AgentContextToolResponse.ActiveNurseCallContext;
import com.armi.project.agent.dto.response.AgentContextToolResponse.AgentContextToolData;
import com.armi.project.agent.dto.response.AgentContextToolResponse.ConversationMessage;
import com.armi.project.agent.dto.response.AgentContextToolResponse.TabletRuntimeContext;
import com.armi.project.agent.service.AgentContextToolService;

class AgentContextToolControllerTest {

	@Test
	@DisplayName("Agent 문맥 조회 Tool API는 success/data/error 응답을 반환한다")
	void getContext_success() throws Exception {
		AgentContextToolService service = org.mockito.Mockito.mock(AgentContextToolService.class);
		MockMvc mockMvc = MockMvcBuilders
			.standaloneSetup(new AgentContextToolController(service))
			.build();

		when(service.getContext(any())).thenReturn(createResponse());

		mockMvc.perform(post("/internal/api/v1/agent-tools/context")
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{
					  "requestId": 7001,
					  "sessionId": 3001,
					  "tabletId": "TAB-05",
					  "patientId": 101,
					  "contextWindowSize": 5,
					  "includeConversationHistory": true,
					  "includeActiveMission": true,
					  "includeActiveNurseCall": true,
					  "includeTabletRuntime": true
					}
					"""))
			.andExpect(status().isOk())
			.andExpect(jsonPath("$.success").value(true))
			.andExpect(jsonPath("$.data.requestId").value(7001))
			.andExpect(jsonPath("$.data.conversationHistory[0].speaker").value("USER"))
			.andExpect(jsonPath("$.data.activeMission.hasActiveMission").value(true))
			.andExpect(jsonPath("$.data.tabletRuntime.robotId").value("ROBOT-01"))
			.andExpect(jsonPath("$.error").doesNotExist());
	}

	private AgentContextToolResponse createResponse() {
		return AgentContextToolResponse.success(new AgentContextToolData(
			7001L,
			3001L,
			"TAB-05",
			101L,
			List.of(new ConversationMessage(
				"USER",
				"물 좀 가져다줘",
				OffsetDateTime.parse("2026-04-24T10:29:10+09:00")
			)),
			new ActiveMissionContext(true, 4998L, "ROBOT_ACTION", "DELIVER_OBJECT", "IN_PROGRESS", "물"),
			ActiveNurseCallContext.empty(),
			new TabletRuntimeContext(
				true,
				true,
				false,
				"ROBOT-01",
				12L,
				OffsetDateTime.parse("2026-04-24T10:30:00+09:00")
			)
		));
	}
}
