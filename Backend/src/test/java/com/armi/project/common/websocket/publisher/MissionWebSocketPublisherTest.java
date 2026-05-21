package com.armi.project.common.websocket.publisher;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.messaging.simp.SimpMessagingTemplate;

import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCompletedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionFailedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionProgressEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.fasterxml.jackson.databind.ObjectMapper;

class MissionWebSocketPublisherTest {

	private static final Long MISSION_ID = 1L;
	private static final String MISSION_DESTINATION = "/topic/missions/1";

	private MissionWebSocketPublisher publisher;
	private SimpMessagingTemplate messagingTemplate;

	@BeforeEach
	void setUp() {
		messagingTemplate = mock(SimpMessagingTemplate.class);
		WebSocketEventPublisher webSocketEventPublisher = new WebSocketEventPublisher(
			messagingTemplate,
			new WebSocketPayloadFlattener(new ObjectMapper().findAndRegisterModules())
		);
		publisher = new MissionWebSocketPublisher(webSocketEventPublisher);
	}

	@Test
	@DisplayName("publishMissionProgress publishes flat MISSION_PROGRESS to mission channel")
	void publishMissionProgress_publishesMissionProgressEvent() {
		boolean result = publisher.publishMissionProgress(
			MISSION_ID,
			new MissionProgressEventPayload(MISSION_ID, "EXECUTING", "grasp", 50, "progress", 1)
		);

		assertThat(result).isTrue();
		assertThat(capturePublishedEvent()).containsEntry("type", "MISSION_PROGRESS");
	}

	@Test
	@DisplayName("publishMissionCompleted publishes flat MISSION_COMPLETED to mission channel")
	void publishMissionCompleted_publishesMissionCompletedEvent() {
		boolean result = publisher.publishMissionCompleted(
			MISSION_ID,
			new MissionCompletedEventPayload(MISSION_ID, "COMPLETED", "SUCCESS", "completed")
		);

		assertThat(result).isTrue();
		assertThat(capturePublishedEvent()).containsEntry("type", "MISSION_COMPLETED");
	}

	@Test
	@DisplayName("publishMissionFailed publishes flat MISSION_FAILED to mission channel")
	void publishMissionFailed_publishesMissionFailedEvent() {
		boolean result = publisher.publishMissionFailed(
			MISSION_ID,
			new MissionFailedEventPayload(MISSION_ID, "FAILED", "CONTROL_TIMEOUT", "timeout", "failed", 2)
		);

		assertThat(result).isTrue();
		assertThat(capturePublishedEvent()).containsEntry("type", "MISSION_FAILED");
	}

	@Test
	@DisplayName("publishCanceled publishes flat MISSION_CANCELED to mission channel")
	void publishCanceled_publishesMissionCanceledEvent() {
		boolean result = publisher.publishCanceled(
			MISSION_ID,
			new MissionCanceledEventPayload(MISSION_ID, 10L, 20L, "TAB-01", MissionStatus.CANCELED, "user cancel", "canceled", null)
		);

		assertThat(result).isTrue();
		assertThat(capturePublishedEvent()).containsEntry("type", "MISSION_CANCELED");
	}

	@Test
	@DisplayName("publishSafetyStop publishes flat SAFETY_STOP to mission channel")
	void publishSafetyStop_publishesSafetyStopEvent() {
		boolean result = publisher.publishSafetyStop(
			MISSION_ID,
			new SafetyStopEventPayload(MISSION_ID, "ROBOT-01", "SAFETY_STOP", "safety stop", "EMERGENCY_STOP")
		);

		assertThat(result).isTrue();
		assertThat(capturePublishedEvent()).containsEntry("type", "SAFETY_STOP");
	}

	private Map<String, Object> capturePublishedEvent() {
		ArgumentCaptor<Map<String, Object>> captor = ArgumentCaptor.forClass(Map.class);
		verify(messagingTemplate).convertAndSend(eq(MISSION_DESTINATION), captor.capture());
		return captor.getValue();
	}
}
