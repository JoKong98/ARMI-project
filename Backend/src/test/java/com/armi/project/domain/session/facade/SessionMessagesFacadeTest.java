package com.armi.project.domain.session.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.List;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.session.converter.SessionMessagesConverter;
import com.armi.project.domain.session.dto.response.SessionMessagesResponse;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.exception.SessionErrorCode;
import com.armi.project.domain.session.service.SessionService;

@ExtendWith(MockitoExtension.class)
class SessionMessagesFacadeTest {

	@Mock
	private SessionService sessionService;

	@Mock
	private ChatMessageService chatMessageService;

	@Test
	@DisplayName("세션 대화 내역을 USER와 AI 메시지로 펼쳐 조회한다")
	void getSessionMessages_success() {
		SessionMessagesFacade facade = createFacade();
		Session session = createSession();
		ChatMessage chatMessage = createChatMessage();

		when(sessionService.getSession(3001L)).thenReturn(session);
		when(chatMessageService.getMessagesBySessionId(3001L)).thenReturn(List.of(chatMessage));

		SessionMessagesResponse response = facade.getSessionMessages(3001L, createPrincipal("TAB-05"));

		assertThat(response.sessionId()).isEqualTo(3001L);
		assertThat(response.chatMessages()).hasSize(2);
		assertThat(response.chatMessages().get(0).speaker()).isEqualTo("USER");
		assertThat(response.chatMessages().get(0).text()).isEqualTo("물 좀 가져다줘");
		assertThat(response.chatMessages().get(1).speaker()).isEqualTo("AI");
		assertThat(response.chatMessages().get(1).text()).isEqualTo("네, 생수를 가져다드릴게요.");
	}

	@Test
	@DisplayName("태블릿 토큰의 tabletId가 세션의 tabletId와 다르면 접근 거부 예외가 발생한다")
	void getSessionMessages_accessDenied() {
		SessionMessagesFacade facade = createFacade();

		when(sessionService.getSession(3001L)).thenReturn(createSession());

		assertThatThrownBy(() -> facade.getSessionMessages(3001L, createPrincipal("TAB-99")))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(SessionErrorCode.SESSION_ACCESS_DENIED));
		verify(chatMessageService, never()).getMessagesBySessionId(3001L);
	}

	private SessionMessagesFacade createFacade() {
		return new SessionMessagesFacade(
			sessionService,
			chatMessageService,
			new SessionMessagesConverter()
		);
	}

	private Session createSession() {
		Session session = Session.create(101L, "TAB-05", 12L);
		setField(session, "sessionId", 3001L);
		return session;
	}

	private ChatMessage createChatMessage() {
		ChatMessage chatMessage = ChatMessage.create(7001L, 3001L, 101L, "물 좀 가져다줘");
		chatMessage.respond("네, 생수를 가져다드릴게요.", Intent.DELIVER_OBJECT, TaskType.ROBOT_ACTION);
		setField(chatMessage, "chatMessageId", 11001L);
		setField(chatMessage, "createdAt", OffsetDateTime.parse("2026-04-24T10:29:10+09:00"));
		setField(chatMessage, "respondedAt", OffsetDateTime.parse("2026-04-24T10:29:12+09:00"));
		return chatMessage;
	}

	private JwtAuthenticationPrincipal createPrincipal(String tabletId) {
		return new JwtAuthenticationPrincipal(tabletId, TokenType.TABLET, tabletId, 101L, 12L, null, null, null, null);
	}
}
