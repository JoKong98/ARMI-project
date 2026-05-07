package com.armi.project.domain.tablet.converter;

import org.springframework.stereotype.Component;

import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.tablet.dto.response.PatientRequestCreateResponse;

@Component
public class TabletRequestConverter {

	public PatientRequestCreateResponse toResponse(Request request, Session session, ChatMessage chatMessage) {
		return new PatientRequestCreateResponse(
			request.getRequestId(),
			session.getSessionId(),
			chatMessage.getChatMessageId(),
			request.getRequestStatus().name(),
			request.getCreatedAt()
		);
	}
}
