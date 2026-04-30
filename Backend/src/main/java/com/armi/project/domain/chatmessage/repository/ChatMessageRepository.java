package com.armi.project.domain.chatmessage.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.chatmessage.entity.ChatMessage;

public interface ChatMessageRepository extends JpaRepository<ChatMessage, Long> {
}
