package com.armi.project.common.websocket.publisher;

import com.armi.project.common.websocket.destination.WebSocketDestinations;
import com.armi.project.common.websocket.dto.payload.ConfirmationRequiredEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCompletedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionFailedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionProgressEventPayload;
import com.armi.project.common.websocket.dto.payload.NurseCallEventPayload;
import com.armi.project.common.websocket.dto.payload.PatientInquiryEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.common.websocket.dto.payload.SessionChatMessageEventPayload;
import com.armi.project.common.websocket.dto.payload.SessionConfirmationRequiredEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletAiResponseEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletChatMessageEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletRequestEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
public class TabletWebSocketPublisher {

	private final WebSocketEventPublisher webSocketEventPublisher;

	public boolean requestReceived(String tabletId, TabletRequestEventPayload payload) {
		return webSocketEventPublisher.publishFlat(
			WebSocketDestinations.tablet(tabletId),
			WebSocketEventType.REQUEST_RECEIVED,
			payload
		);
	}

	public boolean aiResponse(String tabletId, TabletAiResponseEventPayload payload) {
		return publish(tabletId, WebSocketEventType.AI_RESPONSE, payload);
	}

	public boolean chatMessageCreated(String tabletId, TabletChatMessageEventPayload payload) {
		return webSocketEventPublisher.publishFlat(
			WebSocketDestinations.tablet(tabletId),
			WebSocketEventType.CHAT_MESSAGE_CREATED,
			payload
		);
	}

	public boolean publishSessionChatMessage(
		String tabletId,
		Long sessionId,
		SessionChatMessageEventPayload payload
	) {
		return webSocketEventPublisher.publishFlat(
			WebSocketDestinations.tabletSession(tabletId, sessionId),
			WebSocketEventType.CHAT_MESSAGE_CREATED,
			payload
		);
	}

	public boolean confirmationRequired(String tabletId, ConfirmationRequiredEventPayload payload) {
		return publish(tabletId, WebSocketEventType.CONFIRMATION_REQUIRED, payload);
	}

	public boolean publishSessionConfirmationRequired(
		String tabletId,
		Long sessionId,
		SessionConfirmationRequiredEventPayload payload
	) {
		return webSocketEventPublisher.publishFlat(
			WebSocketDestinations.tabletSession(tabletId, sessionId),
			WebSocketEventType.CONFIRMATION_REQUIRED,
			payload
		);
	}

	public boolean missionCreated(String tabletId, MissionCreatedEventPayload payload) {
		return publish(tabletId, WebSocketEventType.MISSION_CREATED, payload);
	}

	public boolean safetyStop(String tabletId, SafetyStopEventPayload payload) {
		return publish(tabletId, WebSocketEventType.SAFETY_STOP, payload);
	}

	public boolean missionProgress(String tabletId, MissionEventPayload payload) {
		return publish(tabletId, WebSocketEventType.MISSION_PROGRESS, payload);
	}

	public boolean missionProgress(String tabletId, MissionProgressEventPayload payload) {
		return publish(tabletId, WebSocketEventType.MISSION_PROGRESS, payload);
	}

	public boolean missionCompleted(String tabletId, MissionEventPayload payload) {
		return publish(tabletId, WebSocketEventType.MISSION_COMPLETED, payload);
	}

	public boolean missionCompleted(String tabletId, MissionCompletedEventPayload payload) {
		return publish(tabletId, WebSocketEventType.MISSION_COMPLETED, payload);
	}

	public boolean missionFailed(String tabletId, MissionEventPayload payload) {
		return publish(tabletId, WebSocketEventType.MISSION_FAILED, payload);
	}

	public boolean missionFailed(String tabletId, MissionFailedEventPayload payload) {
		return publish(tabletId, WebSocketEventType.MISSION_FAILED, payload);
	}

	public boolean missionCanceled(String tabletId, MissionCanceledEventPayload payload) {
		return publish(tabletId, WebSocketEventType.MISSION_CANCELED, payload);
	}

	public boolean nurseCallCreated(String tabletId, NurseCallEventPayload payload) {
		return publish(tabletId, WebSocketEventType.NURSE_CALL_CREATED, payload);
	}

	public boolean nurseCallStatusChanged(String tabletId, NurseCallEventPayload payload) {
		return publish(tabletId, WebSocketEventType.NURSE_CALL_STATUS_CHANGED, payload);
	}

	public boolean inquirySaved(String tabletId, PatientInquiryEventPayload payload) {
		return publish(tabletId, WebSocketEventType.INQUIRY_SAVED, payload);
	}

	public boolean inquiryStatusChanged(String tabletId, PatientInquiryEventPayload payload) {
		return publish(tabletId, WebSocketEventType.INQUIRY_STATUS_CHANGED, payload);
	}

	public boolean error(String tabletId, Object payload) {
		return publish(tabletId, WebSocketEventType.ERROR, payload);
	}

	private boolean publish(String tabletId, WebSocketEventType type, Object payload) {
		return webSocketEventPublisher.publish(WebSocketDestinations.tablet(tabletId), type, payload);
	}

	private boolean publishSession(String tabletId, Long sessionId, WebSocketEventType type, Object payload) {
		return webSocketEventPublisher.publish(WebSocketDestinations.tabletSession(tabletId, sessionId), type, payload);
	}
}
