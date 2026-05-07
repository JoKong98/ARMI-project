package com.armi.project.realtime.publisher;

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
