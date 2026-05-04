package com.armi.project.domain.chatmessage.service;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class ChatMessageServiceImpl implements ChatMessageService {

	private final ChatMessageRepository chatMessageRepository;

	@Override
	@Transactional
	public ChatMessage createUserMessage(Long requestId, Long sessionId, Long patientId, String userText) {
		return chatMessageRepository.save(ChatMessage.create(requestId, sessionId, patientId, userText));
	}

	@Override
	@Transactional(readOnly = true)
	public List<ChatMessage> getMessagesBySessionId(Long sessionId) {
		return chatMessageRepository.findBySessionIdOrderByCreatedAtAsc(sessionId);
	}
}
