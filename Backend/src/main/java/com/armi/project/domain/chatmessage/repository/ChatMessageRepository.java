package com.armi.project.domain.chatmessage.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.armi.project.domain.chatmessage.entity.ChatMessage;

public interface ChatMessageRepository extends JpaRepository<ChatMessage, Long> {

	List<ChatMessage> findBySessionIdOrderByCreatedAtAsc(Long sessionId);

	Optional<ChatMessage> findTopByRequestIdOrderByCreatedAtDesc(Long requestId);

	@Query("""
		SELECT c
		FROM ChatMessage c
		WHERE c.sessionId = :sessionId
			AND c.requestId <> :requestId
			AND c.respondedAt IS NOT NULL
		ORDER BY c.createdAt DESC
		""")
	List<ChatMessage> findCompletedContextMessages(
		@Param("sessionId") Long sessionId,
		@Param("requestId") Long requestId,
		Pageable pageable
	);
}
