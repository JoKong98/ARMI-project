package com.armi.project.domain.chatmessage.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

import java.util.List;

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
}
