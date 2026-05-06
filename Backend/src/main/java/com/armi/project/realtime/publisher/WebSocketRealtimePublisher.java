package com.armi.project.realtime.publisher;

import org.springframework.stereotype.Component;

import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
import com.armi.project.common.websocket.publisher.TabletWebSocketPublisher;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.realtime.event.InquiryEvent;
import com.armi.project.realtime.event.MissionEvent;
import com.armi.project.realtime.event.NurseCallEvent;
import com.armi.project.realtime.event.TabletEvent;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class WebSocketRealtimePublisher implements RealtimePublisher {

	private final MissionWebSocketPublisher missionWebSocketPublisher;
	private final TabletWebSocketPublisher tabletWebSocketPublisher;

	@Override
	public void publishToTablet(String tabletId, TabletEvent event) {
		if (event == null || WebSocketEventType.MISSION_CANCELED != resolveEventType(event.eventType())) {
			return;
		}
		tabletWebSocketPublisher.missionCanceled(tabletId, toMissionCanceledPayload(event));
	}

	@Override
	public void publishToMission(Long missionId, MissionEvent event) {
		if (event == null || WebSocketEventType.MISSION_CANCELED != resolveEventType(event.eventType())) {
			return;
		}
		missionWebSocketPublisher.publishCanceled(missionId, toMissionCanceledPayload(event));
	}

	@Override
	public void publishNurseCallEvent(NurseCallEvent event) {
	}

	@Override
	public void publishInquiryEvent(InquiryEvent event) {
	}

	private WebSocketEventType resolveEventType(String eventType) {
		if (eventType == null) {
			return null;
		}
		try {
			return WebSocketEventType.valueOf(eventType);
		} catch (IllegalArgumentException e) {
			return null;
		}
	}

	private MissionCanceledEventPayload toMissionCanceledPayload(MissionEvent event) {
		return new MissionCanceledEventPayload(
			event.missionId(),
			event.requestId(),
			event.sessionId(),
			event.tabletId(),
			MissionStatus.CANCELED,
			event.cancelReason(),
			event.message(),
			event.occurredAt()
		);
	}

	private MissionCanceledEventPayload toMissionCanceledPayload(TabletEvent event) {
		return new MissionCanceledEventPayload(
			event.missionId(),
			event.requestId(),
			event.sessionId(),
			event.tabletId(),
			MissionStatus.CANCELED,
			event.cancelReason(),
			event.message(),
			event.occurredAt()
		);
	}
}
