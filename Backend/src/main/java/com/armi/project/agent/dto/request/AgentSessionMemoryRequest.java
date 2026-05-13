package com.armi.project.agent.dto.request;

import java.time.OffsetDateTime;
import java.util.List;

public record AgentSessionMemoryRequest(
	Long sessionId,
	Long patientId,
	String tabletId,
	Long bedStationId,
	OffsetDateTime startedAt,
	OffsetDateTime endedAt,
	List<Message> messages
) {

	public record Message(
		Long chatMessageId,
		Long requestId,
		String speaker,
		String text,
		String intent,
		String taskType,
		OffsetDateTime createdAt
	) {
	}
}
