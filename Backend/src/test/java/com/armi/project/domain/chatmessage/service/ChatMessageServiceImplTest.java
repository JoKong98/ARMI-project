package com.armi.project.domain.chatmessage.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;

@ExtendWith(MockitoExtension.class)
class ChatMessageServiceImplTest {

	@Mock
	private ChatMessageRepository chatMessageRepository;

	@InjectMocks
	private ChatMessageServiceImpl chatMessageService;

	@Test
	@DisplayName("세션 ID 기준으로 대화 이력을 조회한다")
	void getMessagesBySessionId_success() {
		ChatMessage chatMessage = ChatMessage.create(7001L, 3001L, 101L, "물 좀 가져다줘");

		when(chatMessageRepository.findBySessionIdOrderByCreatedAtAsc(3001L)).thenReturn(List.of(chatMessage));

		List<ChatMessage> result = chatMessageService.getMessagesBySessionId(3001L);

		assertThat(result).containsExactly(chatMessage);
	}

	@Test
	@DisplayName("세션의 마지막 대화 활동 시각을 조회한다")
	void findLastActivityAt_success() {
		OffsetDateTime lastActivityAt = OffsetDateTime.parse("2026-05-13T10:15:00+09:00");

		when(chatMessageRepository.findLastActivityAtBySessionId(3001L)).thenReturn(Optional.of(lastActivityAt));

		Optional<OffsetDateTime> result = chatMessageService.findLastActivityAt(3001L);

		assertThat(result).contains(lastActivityAt);
	}
}
