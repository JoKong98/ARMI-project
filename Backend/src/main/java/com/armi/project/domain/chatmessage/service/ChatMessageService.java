package com.armi.project.domain.chatmessage.service;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.TaskType;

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

	ChatMessage respondToMessage(ChatMessage chatMessage, String aiResponseText, Intent intent, TaskType taskType);

	/**
	 * 세션 ID 기준으로 대화 이력을 조회합니다.
	 *
	 * @param sessionId 조회할 세션 ID
	 * @return 대화 이력 목록
	 */
	List<ChatMessage> getMessagesBySessionId(Long sessionId);

	/**
	 * 요청 ID 기준으로 가장 최근 생성된 채팅 메시지를 조회합니다.
	 *
	 * @param requestId 조회할 요청 ID
	 * @return 가장 최근 생성된 채팅 메시지
	 */
	Optional<ChatMessage> findLatestByRequestId(Long requestId);

	Optional<OffsetDateTime> findLastActivityAt(Long sessionId);

	/**
	 * Agent 문맥 조회용 완료된 대화 이력을 최신순으로 조회합니다.
	 *
	 * @param sessionId 조회할 세션 ID
	 * @param requestId 현재 요청 ID (조회 결과에서 제외)
	 * @param limit 최대 조회 건수
	 * @return 완료된 대화 이력 목록 (최신순)
	 */
	List<ChatMessage> findContextMessages(Long sessionId, Long requestId, int limit);
}
