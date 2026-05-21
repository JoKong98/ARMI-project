package com.armi.project.domain.chatmessage.repository;

import java.time.OffsetDateTime;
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
		SELECT MAX(
			CASE
				WHEN c.respondedAt IS NOT NULL AND c.respondedAt > c.createdAt THEN c.respondedAt
				ELSE c.createdAt
			END
		)
		FROM ChatMessage c
		WHERE c.sessionId = :sessionId
		""")
	Optional<OffsetDateTime> findLastActivityAtBySessionId(@Param("sessionId") Long sessionId);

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
