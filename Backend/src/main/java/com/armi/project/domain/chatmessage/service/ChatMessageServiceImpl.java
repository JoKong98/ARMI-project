package com.armi.project.domain.chatmessage.service;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.TaskType;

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
	@Transactional
	public ChatMessage respondToMessage(
		ChatMessage chatMessage,
		String aiResponseText,
		Intent intent,
		TaskType taskType
	) {
		chatMessage.respond(aiResponseText, intent, taskType);
		return chatMessageRepository.save(chatMessage);
	}

	@Override
	@Transactional(readOnly = true)
	public List<ChatMessage> getMessagesBySessionId(Long sessionId) {
		return chatMessageRepository.findBySessionIdOrderByCreatedAtAsc(sessionId);
	}

	@Override
	@Transactional(readOnly = true)
	public Optional<ChatMessage> findLatestByRequestId(Long requestId) {
		return chatMessageRepository.findTopByRequestIdOrderByCreatedAtDesc(requestId);
	}

	@Override
	@Transactional(readOnly = true)
	public Optional<OffsetDateTime> findLastActivityAt(Long sessionId) {
		return chatMessageRepository.findLastActivityAtBySessionId(sessionId);
	}

	@Override
	@Transactional(readOnly = true)
	public List<ChatMessage> findContextMessages(Long sessionId, Long requestId, int limit) {
		return chatMessageRepository.findCompletedContextMessages(sessionId, requestId, PageRequest.of(0, limit));
	}
}
