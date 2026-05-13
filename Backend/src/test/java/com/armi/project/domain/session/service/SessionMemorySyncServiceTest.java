package com.armi.project.domain.session.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.List;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.agent.client.AgentSessionMemoryClient;
import com.armi.project.agent.dto.request.AgentSessionMemoryRequest;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.session.entity.Session;

@ExtendWith(MockitoExtension.class)
class SessionMemorySyncServiceTest {

	@Mock
	private ChatMessageService chatMessageService;

	@Mock
	private AgentSessionMemoryClient agentSessionMemoryClient;

	@Test
	@DisplayName("세션 대화의 사용자 발화와 AI 응답을 Agent memory 요청으로 변환한다")
	void requestMemoryExtraction_convertsChatMessages() {
		Session session = createSession();
		ChatMessage chatMessage = ChatMessage.create(7001L, 3001L, 101L, "물 말고 주스");
		chatMessage.respond("주스를 가져다드릴게요.", Intent.DELIVER_OBJECT, TaskType.ROBOT_ACTION);
		setField(chatMessage, "chatMessageId", 9001L);
		setField(chatMessage, "createdAt", OffsetDateTime.parse("2026-05-13T10:00:00+09:00"));
		setField(chatMessage, "respondedAt", OffsetDateTime.parse("2026-05-13T10:00:03+09:00"));
		when(chatMessageService.getMessagesBySessionId(3001L)).thenReturn(List.of(chatMessage));

		SessionMemorySyncService service = new SessionMemorySyncService(chatMessageService, agentSessionMemoryClient);
		service.requestMemoryExtraction(session);

		ArgumentCaptor<AgentSessionMemoryRequest> captor = ArgumentCaptor.forClass(AgentSessionMemoryRequest.class);
		verify(agentSessionMemoryClient).requestMemoryExtraction(captor.capture());
		AgentSessionMemoryRequest request = captor.getValue();
		assertThat(request.sessionId()).isEqualTo(3001L);
		assertThat(request.patientId()).isEqualTo(101L);
		assertThat(request.tabletId()).isEqualTo("TAB-05");
		assertThat(request.bedStationId()).isEqualTo(12L);
		assertThat(request.messages()).hasSize(2);
		assertThat(request.messages().get(0).speaker()).isEqualTo("USER");
		assertThat(request.messages().get(0).text()).isEqualTo("물 말고 주스");
		assertThat(request.messages().get(1).speaker()).isEqualTo("AI");
		assertThat(request.messages().get(1).text()).isEqualTo("주스를 가져다드릴게요.");
		assertThat(request.messages().get(1).intent()).isEqualTo("DELIVER_OBJECT");
		assertThat(request.messages().get(1).taskType()).isEqualTo("ROBOT_ACTION");
	}

	@Test
	@DisplayName("저장된 대화가 없으면 Agent memory 요청을 보내지 않는다")
	void requestMemoryExtraction_noMessages_skipsAgentRequest() {
		Session session = createSession();
		when(chatMessageService.getMessagesBySessionId(3001L)).thenReturn(List.of());

		SessionMemorySyncService service = new SessionMemorySyncService(chatMessageService, agentSessionMemoryClient);
		service.requestMemoryExtraction(session);

		verify(agentSessionMemoryClient, never()).requestMemoryExtraction(any());
	}

	private Session createSession() {
		Session session = Session.create(101L, "TAB-05", 12L);
		setField(session, "sessionId", 3001L);
		setField(session, "startedAt", OffsetDateTime.parse("2026-05-13T09:00:00+09:00"));
		setField(session, "endedAt", OffsetDateTime.parse("2026-05-13T10:30:00+09:00"));
		return session;
	}
}
