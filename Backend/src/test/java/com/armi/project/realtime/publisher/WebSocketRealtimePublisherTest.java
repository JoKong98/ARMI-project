package com.armi.project.realtime.publisher;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.time.OffsetDateTime;
import java.util.Arrays;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.messaging.simp.SimpMessagingTemplate;

import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
import com.armi.project.common.websocket.publisher.TabletWebSocketPublisher;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.realtime.event.MissionEvent;
import com.armi.project.realtime.event.TabletEvent;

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
