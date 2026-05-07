package com.armi.project.domain.session.facade;

import java.util.List;

import org.springframework.stereotype.Component;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.session.converter.SessionMessagesConverter;
import com.armi.project.domain.session.dto.response.SessionMessagesResponse;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.exception.SessionErrorCode;
import com.armi.project.domain.session.service.SessionService;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class SessionMessagesFacade {

	private final SessionService sessionService;
	private final ChatMessageService chatMessageService;
	private final SessionMessagesConverter sessionMessagesConverter;

	public SessionMessagesResponse getSessionMessages(Long sessionId, JwtAuthenticationPrincipal principal) {
		Session session = sessionService.getSession(sessionId);
		validateSessionAccess(session, principal);

		List<ChatMessage> chatMessages = chatMessageService.getMessagesBySessionId(sessionId);
		return sessionMessagesConverter.toResponse(session, chatMessages);
	}

	private void validateSessionAccess(Session session, JwtAuthenticationPrincipal principal) {
		if (principal == null || principal.tokenType() != TokenType.TABLET) {
			throw new BusinessException(SessionErrorCode.SESSION_ACCESS_DENIED);
		}
		if (principal.tabletId() == null || !principal.tabletId().equals(session.getTabletId())) {
			throw new BusinessException(SessionErrorCode.SESSION_ACCESS_DENIED);
		}
	}
}
