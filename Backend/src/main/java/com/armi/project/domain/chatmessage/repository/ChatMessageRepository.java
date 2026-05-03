package com.armi.project.domain.chatmessage.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.chatmessage.entity.ChatMessage;

public interface ChatMessageRepository extends JpaRepository<ChatMessage, Long> {

	List<ChatMessage> findBySessionIdOrderByCreatedAtAsc(Long sessionId);
}
