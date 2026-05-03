package com.armi.project.domain.session.dto.response;

import java.time.OffsetDateTime;
import java.util.List;

public record SessionMessagesResponse(
	Long sessionId,
	List<ChatMessageResponse> chatMessages
) {

	public record ChatMessageResponse(
		Long chatMessageId,
		Long requestId,
		String speaker,
		String text,
		OffsetDateTime createdAt
	) {
	}
}
