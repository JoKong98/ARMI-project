package com.armi.project.common.websocket.publisher;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.messaging.simp.SimpMessagingTemplate;

import com.armi.project.common.websocket.dto.WebSocketEvent;
import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCompletedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionFailedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionProgressEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.mission.entity.MissionStatus;

class MissionWebSocketPublisherTest {

	private static final Long MISSION_ID = 1L;
	private static final String MISSION_DESTINATION = "/topic/missions/1";

	private MissionWebSocketPublisher publisher;
	private SimpMessagingTemplate messagingTemplate;

	@BeforeEach
	void setUp() {
		messagingTemplate = mock(SimpMessagingTemplate.class);
		WebSocketEventPublisher webSocketEventPublisher = new WebSocketEventPublisher(messagingTemplate);
		publisher = new MissionWebSocketPublisher(webSocketEventPublisher);
	}

	@Test
	@DisplayName("publishMissionProgress publishes MISSION_PROGRESS envelope to mission channel")
	void publishMissionProgress_publishesMissionProgressEvent() {
		MissionProgressEventPayload payload = new MissionProgressEventPayload(
			MISSION_ID,
			"EXECUTING",
			"grasp",
			50,
			"progress",
			1
		);

		boolean result = publisher.publishMissionProgress(MISSION_ID, payload);

		WebSocketEvent<?> event = capturePublishedEvent();
		assertThat(result).isTrue();
		assertThat(event.eventId()).isNotBlank();
		assertThat(event.eventType()).isEqualTo(WebSocketEventType.MISSION_PROGRESS);
		assertThat(event.occurredAt()).isNotNull();
		assertThat(event.payload()).isSameAs(payload);
	}

	@Test
	@DisplayName("publishMissionCompleted publishes MISSION_COMPLETED envelope to mission channel")
	void publishMissionCompleted_publishesMissionCompletedEvent() {
		MissionCompletedEventPayload payload = new MissionCompletedEventPayload(
			MISSION_ID,
			"COMPLETED",
			"SUCCESS",
			"completed"
		);

		boolean result = publisher.publishMissionCompleted(MISSION_ID, payload);

		WebSocketEvent<?> event = capturePublishedEvent();
		assertThat(result).isTrue();
		assertThat(event.eventType()).isEqualTo(WebSocketEventType.MISSION_COMPLETED);
		assertThat(event.payload()).isSameAs(payload);
	}

	@Test
	@DisplayName("publishMissionFailed publishes MISSION_FAILED envelope to mission channel")
	void publishMissionFailed_publishesMissionFailedEvent() {
		MissionFailedEventPayload payload = new MissionFailedEventPayload(
			MISSION_ID,
			"FAILED",
			"CONTROL_TIMEOUT",
			"timeout",
			"failed",
			2
		);

		boolean result = publisher.publishMissionFailed(MISSION_ID, payload);

		WebSocketEvent<?> event = capturePublishedEvent();
		assertThat(result).isTrue();
		assertThat(event.eventType()).isEqualTo(WebSocketEventType.MISSION_FAILED);
		assertThat(event.payload()).isSameAs(payload);
	}

	@Test
	@DisplayName("publishCanceled publishes MISSION_CANCELED envelope to mission channel")
	void publishCanceled_publishesMissionCanceledEvent() {
		MissionCanceledEventPayload payload = new MissionCanceledEventPayload(
			MISSION_ID,
			10L,
			20L,
			"TAB-01",
			MissionStatus.CANCELED,
			"user cancel",
			"canceled",
			null
		);

		boolean result = publisher.publishCanceled(MISSION_ID, payload);

		WebSocketEvent<?> event = capturePublishedEvent();
		assertThat(result).isTrue();
		assertThat(event.eventType()).isEqualTo(WebSocketEventType.MISSION_CANCELED);
		assertThat(event.payload()).isSameAs(payload);
	}

	@Test
	@DisplayName("publishSafetyStop publishes SAFETY_STOP envelope to mission channel")
	void publishSafetyStop_publishesSafetyStopEvent() {
		SafetyStopEventPayload payload = new SafetyStopEventPayload(
			MISSION_ID,
			"ROBOT-01",
			"SAFETY_STOP",
			"safety stop",
			"EMERGENCY_STOP"
		);

		boolean result = publisher.publishSafetyStop(MISSION_ID, payload);

		WebSocketEvent<?> event = capturePublishedEvent();
		assertThat(result).isTrue();
		assertThat(event.eventType()).isEqualTo(WebSocketEventType.SAFETY_STOP);
		assertThat(event.payload()).isSameAs(payload);
	}

	private WebSocketEvent<?> capturePublishedEvent() {
		ArgumentCaptor<WebSocketEvent<?>> captor = ArgumentCaptor.forClass(WebSocketEvent.class);
		verify(messagingTemplate).convertAndSend(eq(MISSION_DESTINATION), captor.capture());
		return captor.getValue();
	}
}
