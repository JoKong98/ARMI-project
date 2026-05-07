package com.armi.project.domain.request.dto.response;

public record RequestStatusResponse(
	Long requestId,
	Long sessionId,
	String requestStatus,
	MissionSummary mission,
	LatestMessage latestMessage,
	String failReason
) {

	public record MissionSummary(
		Long missionId,
		String missionStatus,
		String taskType,
		String intent
	) {
	}

	public record LatestMessage(
		Long chatMessageId,
		String userText,
		String aiResponseText
	) {
	}
}
