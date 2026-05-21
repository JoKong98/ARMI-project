package com.armi.project.domain.session.converter;

import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

import org.springframework.stereotype.Component;

import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.session.dto.response.SessionMessagesResponse;
import com.armi.project.domain.session.dto.response.SessionMessagesResponse.ChatMessageResponse;
import com.armi.project.domain.session.entity.Session;

@Component
public class SessionMessagesConverter {

	private static final String USER_SPEAKER = "USER";
	private static final String AI_SPEAKER = "AI";

	public SessionMessagesResponse toResponse(Session session, List<ChatMessage> chatMessages) {
		List<ChatMessageResponse> responses = chatMessages.stream()
			.flatMap(this::toMessageResponses)
			.sorted(Comparator.comparing(ChatMessageResponse::createdAt))
			.toList();

		return new SessionMessagesResponse(session.getSessionId(), responses);
	}

	private Stream<ChatMessageResponse> toMessageResponses(ChatMessage chatMessage) {
		Stream<ChatMessageResponse> userMessage = Stream.of(new ChatMessageResponse(
			chatMessage.getChatMessageId(),
			chatMessage.getRequestId(),
			USER_SPEAKER,
			chatMessage.getUserText(),
			chatMessage.getCreatedAt()
		));

		if (chatMessage.getAiResponseText() == null || chatMessage.getRespondedAt() == null) {
			return userMessage;
		}

		ChatMessageResponse aiMessage = new ChatMessageResponse(
			chatMessage.getChatMessageId(),
			chatMessage.getRequestId(),
			AI_SPEAKER,
			chatMessage.getAiResponseText(),
			chatMessage.getRespondedAt()
		);
		return Stream.concat(userMessage, Stream.of(aiMessage));
	}
}
