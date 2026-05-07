package com.armi.project.realtime.publisher;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.time.OffsetDateTime;
import java.util.Arrays;
import java.util.Map;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.messaging.simp.SimpMessagingTemplate;

import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletAiResponseEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletChatMessageEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletRequestEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
import com.armi.project.common.websocket.publisher.TabletWebSocketPublisher;
import com.armi.project.common.websocket.publisher.WebSocketEventPublisher;
import com.armi.project.common.websocket.publisher.WebSocketPayloadFlattener;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.realtime.event.MissionEvent;
import com.armi.project.realtime.event.TabletEvent;
import com.fasterxml.jackson.databind.ObjectMapper;

@ExtendWith(MockitoExtension.class)
class WebSocketRealtimePublisherTest {

	private static final Long MISSION_ID = 5001L;
	private static final String TABLET_ID = "TAB-05";

	@InjectMocks
	private WebSocketRealtimePublisher publisher;

	@Mock
	private MissionWebSocketPublisher missionWebSocketPublisher;

	@Mock
	private TabletWebSocketPublisher tabletWebSocketPublisher;

	@Test
	@DisplayName("tablet request received event delegates to tablet WebSocket publisher")
	void publishTabletRequestReceived_delegatesToTabletPublisher() {
		publisher.publishTabletRequestReceived(TABLET_ID, 7001L, 3001L, "RECEIVED");

		ArgumentCaptor<TabletRequestEventPayload> payloadCaptor = ArgumentCaptor.forClass(TabletRequestEventPayload.class);
		verify(tabletWebSocketPublisher).requestReceived(eq(TABLET_ID), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().requestId()).isEqualTo(7001L);
		assertThat(payloadCaptor.getValue().sessionId()).isEqualTo(3001L);
		assertThat(payloadCaptor.getValue().requestStatus()).isEqualTo("RECEIVED");
	}

	@Test
	@DisplayName("tablet AI response event delegates to tablet WebSocket publisher")
	void publishTabletAiResponse_delegatesToTabletPublisher() {
		publisher.publishTabletAiResponse(TABLET_ID, 7001L, 3001L, "response");

		ArgumentCaptor<TabletAiResponseEventPayload> payloadCaptor = ArgumentCaptor.forClass(TabletAiResponseEventPayload.class);
		verify(tabletWebSocketPublisher).aiResponse(eq(TABLET_ID), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().responseText()).isEqualTo("response");
	}

	@Test
	@DisplayName("tablet chat message event delegates to tablet WebSocket publisher")
	void publishTabletChatMessageCreated_delegatesToTabletPublisher() {
		publisher.publishTabletChatMessageCreated(TABLET_ID, 3001L, 11001L, "USER", "content");

		ArgumentCaptor<TabletChatMessageEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(TabletChatMessageEventPayload.class);
		verify(tabletWebSocketPublisher).chatMessageCreated(eq(TABLET_ID), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().chatMessageId()).isEqualTo(11001L);
		assertThat(payloadCaptor.getValue().senderType()).isEqualTo("USER");
		assertThat(payloadCaptor.getValue().content()).isEqualTo("content");
	}

	@Test
	@DisplayName("tablet mission created event delegates to tablet WebSocket publisher")
	void publishTabletMissionCreated_delegatesToTabletPublisher() {
		publisher.publishTabletMissionCreated(TABLET_ID, MISSION_ID, 7001L, 3001L, "DELIVER_OBJECT", MissionStatus.READY);

		ArgumentCaptor<MissionCreatedEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(MissionCreatedEventPayload.class);
		verify(tabletWebSocketPublisher).missionCreated(eq(TABLET_ID), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().missionId()).isEqualTo(MISSION_ID);
		assertThat(payloadCaptor.getValue().intent()).isEqualTo("DELIVER_OBJECT");
		assertThat(payloadCaptor.getValue().missionStatus()).isEqualTo(MissionStatus.READY);
	}

	@Test
	@DisplayName("tablet safety stop event delegates to tablet WebSocket publisher")
	void publishTabletSafetyStop_delegatesToTabletPublisher() {
		publisher.publishTabletSafetyStop(TABLET_ID, MISSION_ID, "ROBOT-01", "SAFETY_STOP", "stopped", "ESTOP");

		ArgumentCaptor<SafetyStopEventPayload> payloadCaptor = ArgumentCaptor.forClass(SafetyStopEventPayload.class);
		verify(tabletWebSocketPublisher).safetyStop(eq(TABLET_ID), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().missionId()).isEqualTo(MISSION_ID);
		assertThat(payloadCaptor.getValue().robotId()).isEqualTo("ROBOT-01");
		assertThat(payloadCaptor.getValue().taskStatus()).isEqualTo("SAFETY_STOP");
		assertThat(payloadCaptor.getValue().errorCode()).isEqualTo("ESTOP");
	}

	@Test
	@DisplayName("tablet error event delegates to tablet WebSocket publisher")
	void publishTabletError_delegatesToTabletPublisher() {
		publisher.publishTabletError(TABLET_ID, 7001L, 3001L, "Agent Plan failed.");

		ArgumentCaptor<TabletEvent> payloadCaptor = ArgumentCaptor.forClass(TabletEvent.class);
		verify(tabletWebSocketPublisher).error(eq(TABLET_ID), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().eventType()).isEqualTo(WebSocketEventType.ERROR.name());
		assertThat(payloadCaptor.getValue().requestId()).isEqualTo(7001L);
		assertThat(payloadCaptor.getValue().sessionId()).isEqualTo(3001L);
		assertThat(payloadCaptor.getValue().tabletId()).isEqualTo(TABLET_ID);
		assertThat(payloadCaptor.getValue().message()).isEqualTo("Agent Plan failed.");
	}

	@Test
	@DisplayName("MISSION_CANCELED mission event delegates to mission WebSocket publisher")
	void publishToMission_missionCanceled_delegatesToMissionPublisher() {
		OffsetDateTime occurredAt = OffsetDateTime.now();
		MissionEvent event = new MissionEvent(
			WebSocketEventType.MISSION_CANCELED.name(),
			MISSION_ID,
			7001L,
			3001L,
			TABLET_ID,
			MissionStatus.CANCELED.name(),
			"user cancel",
			"mission canceled",
			occurredAt
		);

		publisher.publishToMission(MISSION_ID, event);

		ArgumentCaptor<MissionCanceledEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(MissionCanceledEventPayload.class);
		verify(missionWebSocketPublisher).publishCanceled(eq(MISSION_ID), payloadCaptor.capture());
		MissionCanceledEventPayload payload = payloadCaptor.getValue();
		assertThat(payload.missionId()).isEqualTo(MISSION_ID);
		assertThat(payload.requestId()).isEqualTo(7001L);
		assertThat(payload.sessionId()).isEqualTo(3001L);
		assertThat(payload.tabletId()).isEqualTo(TABLET_ID);
		assertThat(payload.missionStatus()).isEqualTo(MissionStatus.CANCELED);
		assertThat(payload.cancelReason()).isEqualTo("user cancel");
		assertThat(payload.message()).isEqualTo("mission canceled");
		assertThat(payload.occurredAt()).isEqualTo(occurredAt);
	}

	@Test
	@DisplayName("MISSION_CANCELED tablet event delegates to tablet WebSocket publisher")
	void publishToTablet_missionCanceled_delegatesToTabletPublisher() {
		OffsetDateTime occurredAt = OffsetDateTime.now();
		TabletEvent event = new TabletEvent(
			WebSocketEventType.MISSION_CANCELED.name(),
			MISSION_ID,
			7001L,
			3001L,
			TABLET_ID,
			MissionStatus.CANCELED.name(),
			"user cancel",
			"mission canceled",
			occurredAt
		);

		publisher.publishToTablet(TABLET_ID, event);

		ArgumentCaptor<MissionCanceledEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(MissionCanceledEventPayload.class);
		verify(tabletWebSocketPublisher).missionCanceled(eq(TABLET_ID), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().missionStatus()).isEqualTo(MissionStatus.CANCELED);
	}

	@Test
	@DisplayName("MISSION_CANCELED는 publisher layer를 거쳐 최종 flat payload로 발행된다")
	void publishToTablet_missionCanceled_publishesFlatPayload() {
		SimpMessagingTemplate messagingTemplate = mock(SimpMessagingTemplate.class);
		WebSocketPayloadFlattener flattener =
			new WebSocketPayloadFlattener(new ObjectMapper().findAndRegisterModules());
		WebSocketRealtimePublisher realtimePublisher = new WebSocketRealtimePublisher(
			new MissionWebSocketPublisher(new WebSocketEventPublisher(messagingTemplate, flattener)),
			new TabletWebSocketPublisher(new WebSocketEventPublisher(messagingTemplate, flattener))
		);
		TabletEvent event = new TabletEvent(
			WebSocketEventType.MISSION_CANCELED.name(),
			MISSION_ID,
			7001L,
			3001L,
			TABLET_ID,
			MissionStatus.CANCELED.name(),
			"user cancel",
			"mission canceled",
			OffsetDateTime.now()
		);

		realtimePublisher.publishToTablet(TABLET_ID, event);

		ArgumentCaptor<Map<String, Object>> captor = ArgumentCaptor.forClass(Map.class);
		verify(messagingTemplate).convertAndSend(eq("/topic/tablets/" + TABLET_ID), captor.capture());
		assertThat(captor.getValue())
			.containsEntry("type", "MISSION_CANCELED")
			.containsEntry("missionId", MISSION_ID)
			.containsEntry("missionStatus", "CANCELED")
			.containsEntry("message", "mission canceled")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt");
	}

	@Test
	@DisplayName("unsupported mission event type is ignored")
	void publishToMission_unsupportedType_ignoresEvent() {
		MissionEvent event = new MissionEvent(
			WebSocketEventType.MISSION_PROGRESS.name(),
			MISSION_ID,
			7001L,
			3001L,
			TABLET_ID,
			MissionStatus.IN_PROGRESS.name(),
			null,
			"progress",
			OffsetDateTime.now()
		);

		publisher.publishToMission(MISSION_ID, event);

		verifyNoInteractions(missionWebSocketPublisher);
	}

	@Test
	@DisplayName("WebSocketRealtimePublisher does not depend on SimpMessagingTemplate directly")
	void declaredFields_doNotUseSimpMessagingTemplate() {
		boolean hasDirectTemplateField = Arrays.stream(WebSocketRealtimePublisher.class.getDeclaredFields())
			.anyMatch(field -> field.getType().equals(SimpMessagingTemplate.class));

		assertThat(hasDirectTemplateField).isFalse();
	}
}
