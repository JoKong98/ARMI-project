package com.armi.project.domain.chatmessage.service;

import com.armi.project.domain.chatmessage.entity.ChatMessage;

public interface ChatMessageService {

	/**
	 * 사용자 발화를 담은 ChatMessage를 생성하고 저장합니다.
	 *
	 * @param requestId 연결된 요청 ID
	 * @param sessionId 세션 ID
	 * @param patientId 환자 ID
	 * @param userText  사용자 발화 텍스트
	 * @return 저장된 ChatMessage 엔티티
	 */
	ChatMessage createUserMessage(Long requestId, Long sessionId, Long patientId, String userText);
}
