package com.armi.project.realtime.publisher;

import java.time.OffsetDateTime;

import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.realtime.event.InquiryEvent;
import com.armi.project.realtime.event.MissionEvent;
import com.armi.project.realtime.event.NurseCallEvent;
import com.armi.project.realtime.event.TabletEvent;

public interface RealtimePublisher {

	void publishTabletRequestReceived(String tabletId, Long requestId, Long sessionId, String requestStatus);

	void publishTabletAiResponse(String tabletId, Long requestId, Long sessionId, String responseText);

	void publishTabletChatMessageCreated(
		String tabletId,
		Long sessionId,
		Long chatMessageId,
		String senderType,
		String content
	);

	void publishSessionChatMessage(
		String tabletId,
		Long sessionId,
		Long chatMessageId,
		String speaker,
		String text,
		String intent,
		Long missionId,
		OffsetDateTime createdAt
	);

	void publishTabletMissionCreated(
		String tabletId,
		Long missionId,
		Long requestId,
		Long sessionId,
		String taskType,
		String intent,
		MissionStatus missionStatus
	);

	void publishTabletConfirmationRequired(
		String tabletId,
		Long requestId,
		Long sessionId,
		Long chatMessageId,
		String message,
		String intent
	);

	void publishSessionConfirmationRequired(
		String tabletId,
		Long sessionId,
		String speaker,
		String text,
		String intent,
		String missionStatus,
		Boolean requiresConfirmation,
		OffsetDateTime createdAt
	);

	void publishTabletSafetyStop(
		String tabletId,
		Long missionId,
		String robotId,
		String taskStatus,
		String statusMessage,
		String errorCode
	);

	void publishTabletError(String tabletId, Long requestId, Long sessionId, String message);

	void publishToTablet(String tabletId, TabletEvent event);

	void publishToMission(Long missionId, MissionEvent event);

	void publishNurseCallEvent(NurseCallEvent event);

	void publishInquiryEvent(InquiryEvent event);
}
