package com.armi.project.domain.request.converter;

import org.springframework.stereotype.Component;

import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.request.dto.response.RequestStatusResponse;
import com.armi.project.domain.request.entity.Request;

@Component
public class RequestStatusConverter {

	public RequestStatusResponse toResponse(Request request, Mission mission, ChatMessage latestMessage) {
		return new RequestStatusResponse(
			request.getRequestId(),
			request.getSessionId(),
			request.getRequestStatus().name(),
			toMissionSummary(mission),
			toLatestMessage(latestMessage),
			mission == null ? null : mission.getFailReason()
		);
	}

	private RequestStatusResponse.MissionSummary toMissionSummary(Mission mission) {
		if (mission == null) {
			return null;
		}
		return new RequestStatusResponse.MissionSummary(
			mission.getMissionId(),
			mission.getMissionStatus().name(),
			mission.getTaskType().name(),
			mission.getIntent().name()
		);
	}

	private RequestStatusResponse.LatestMessage toLatestMessage(ChatMessage latestMessage) {
		if (latestMessage == null) {
			return null;
		}
		return new RequestStatusResponse.LatestMessage(
			latestMessage.getChatMessageId(),
			latestMessage.getUserText(),
			latestMessage.getAiResponseText()
		);
	}
}
