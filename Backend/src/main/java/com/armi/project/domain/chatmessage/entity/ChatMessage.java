package com.armi.project.domain.chatmessage.entity;

import java.time.OffsetDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.TaskType;

@Entity
@Getter
@Table(name = "chat_messages")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class ChatMessage {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "chat_message_id")
	private Long chatMessageId;

	@Column(name = "request_id", nullable = false, unique = true)
	private Long requestId;

	@Column(name = "session_id", nullable = false)
	private Long sessionId;

	@Column(name = "patient_id", nullable = false)
	private Long patientId;

	@Column(name = "user_text", nullable = false, columnDefinition = "TEXT")
	private String userText;

	@Column(name = "ai_response_text", columnDefinition = "TEXT")
	private String aiResponseText;

	@Enumerated(EnumType.STRING)
	@Column(name = "intent", length = 50)
	private Intent intent;

	@Enumerated(EnumType.STRING)
	@Column(name = "task_type", length = 30)
	private TaskType taskType;

	@Column(name = "created_at", nullable = false)
	private OffsetDateTime createdAt;

	@Column(name = "responded_at")
	private OffsetDateTime respondedAt;

	private ChatMessage(Long requestId, Long sessionId, Long patientId, String userText) {
		this.requestId = requestId;
		this.sessionId = sessionId;
		this.patientId = patientId;
		this.userText = userText;
		this.createdAt = OffsetDateTime.now();
	}

	public static ChatMessage create(Long requestId, Long sessionId, Long patientId, String userText) {
		return new ChatMessage(requestId, sessionId, patientId, userText);
	}

	public void respond(String aiResponseText, Intent intent, TaskType taskType) {
		this.aiResponseText = aiResponseText;
		this.intent = intent;
		this.taskType = taskType;
		this.respondedAt = OffsetDateTime.now();
	}
}
