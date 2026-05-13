package com.armi.project.domain.session.service;

import java.util.ArrayList;
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.agent.client.AgentSessionMemoryClient;
import com.armi.project.agent.dto.request.AgentSessionMemoryRequest;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.session.entity.Session;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Service
@RequiredArgsConstructor
@Slf4j
public class SessionMemorySyncService {

	private static final String SPEAKER_USER = "USER";
	private static final String SPEAKER_AI = "AI";

	private final ChatMessageService chatMessageService;
	private final AgentSessionMemoryClient agentSessionMemoryClient;

	@Transactional(readOnly = true)
	public void requestMemoryExtraction(Session session) {
		List<ChatMessage> chatMessages = chatMessageService.getMessagesBySessionId(session.getSessionId());
		List<AgentSessionMemoryRequest.Message> messages = toMessages(chatMessages);
		if (messages.isEmpty()) {
			log.debug("Skip session memory extraction request. sessionId={}, reason=no_messages", session.getSessionId());
			return;
		}

		AgentSessionMemoryRequest request = new AgentSessionMemoryRequest(
			session.getSessionId(),
			session.getPatientId(),
			session.getTabletId(),
			session.getBedStationId(),
			session.getStartedAt(),
			session.getEndedAt(),
			messages
		);
		boolean accepted = agentSessionMemoryClient.requestMemoryExtraction(request);
		if (accepted) {
			log.info(
				"Agent session memory extraction requested. sessionId={}, messageCount={}",
				session.getSessionId(),
				messages.size()
			);
		}
	}

	private List<AgentSessionMemoryRequest.Message> toMessages(List<ChatMessage> chatMessages) {
		List<AgentSessionMemoryRequest.Message> messages = new ArrayList<>();
		for (ChatMessage chatMessage : chatMessages) {
			messages.add(new AgentSessionMemoryRequest.Message(
				chatMessage.getChatMessageId(),
				chatMessage.getRequestId(),
				SPEAKER_USER,
				chatMessage.getUserText(),
				null,
				null,
				chatMessage.getCreatedAt()
			));
			if (chatMessage.getAiResponseText() == null || chatMessage.getRespondedAt() == null) {
				continue;
			}
			messages.add(new AgentSessionMemoryRequest.Message(
				chatMessage.getChatMessageId(),
				chatMessage.getRequestId(),
				SPEAKER_AI,
				chatMessage.getAiResponseText(),
				chatMessage.getIntent() == null ? null : chatMessage.getIntent().name(),
				chatMessage.getTaskType() == null ? null : chatMessage.getTaskType().name(),
				chatMessage.getRespondedAt()
			));
		}
		return messages;
	}
}
