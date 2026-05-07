package com.armi.project.common.websocket.publisher;

import org.springframework.stereotype.Component;

import com.armi.project.common.websocket.destination.WebSocketDestinations;
import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCompletedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionFailedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionProgressEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class MissionWebSocketPublisher {

	private final WebSocketEventPublisher webSocketEventPublisher;

	public boolean publishMissionProgress(Long missionId, MissionProgressEventPayload payload) {
		return publish(missionId, WebSocketEventType.MISSION_PROGRESS, payload);
	}

	public boolean publishMissionCompleted(Long missionId, MissionCompletedEventPayload payload) {
		return publish(missionId, WebSocketEventType.MISSION_COMPLETED, payload);
	}

	public boolean publishMissionFailed(Long missionId, MissionFailedEventPayload payload) {
		return publish(missionId, WebSocketEventType.MISSION_FAILED, payload);
	}

	public boolean publishCanceled(Long missionId, MissionCanceledEventPayload payload) {
		return publish(missionId, WebSocketEventType.MISSION_CANCELED, payload);
	}

	public boolean publishSafetyStop(Long missionId, SafetyStopEventPayload payload) {
		return publish(missionId, WebSocketEventType.SAFETY_STOP, payload);
	}

	private boolean publish(Long missionId, WebSocketEventType type, Object payload) {
		return webSocketEventPublisher.publish(WebSocketDestinations.mission(missionId), type, payload);
	}
}
