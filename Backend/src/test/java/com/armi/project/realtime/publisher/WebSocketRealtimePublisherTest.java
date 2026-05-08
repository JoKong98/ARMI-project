package com.armi.project.realtime.publisher;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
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
import com.armi.project.common.websocket.dto.payload.ConfirmationRequiredEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.NurseCallEventPayload;
import com.armi.project.common.websocket.dto.payload.PatientInquiryEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.common.websocket.dto.payload.SessionChatMessageEventPayload;
import com.armi.project.common.websocket.dto.payload.SessionConfirmationRequiredEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletAiResponseEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletChatMessageEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletRequestEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
import com.armi.project.common.websocket.publisher.TabletWebSocketPublisher;
import com.armi.project.common.websocket.publisher.NurseCallWebSocketPublisher;
import com.armi.project.common.websocket.publisher.WebSocketEventPublisher;
import com.armi.project.common.websocket.publisher.WebSocketPayloadFlattener;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.realtime.event.MissionEvent;
import com.armi.project.realtime.event.NurseCallEvent;
import com.armi.project.realtime.event.TabletEvent;
import com.armi.project.realtime.event.InquiryEvent;
import com.fasterxml.jackson.databind.ObjectMapper;

import com.armi.project.common.websocket.dto.payload.NurseCallCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.NurseCallStatusChangedEventPayload;
import com.armi.project.common.websocket.publisher.StaffNurseCallWebSocketPublisher;
import com.armi.project.common.websocket.publisher.StaffInquiryWebSocketPublisher;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;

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

	@Mock
	private NurseCallWebSocketPublisher nurseCallWebSocketPublisher;

	@Mock
	private StaffNurseCallWebSocketPublisher staffNurseCallWebSocketPublisher;

	@Mock
	private StaffInquiryWebSocketPublisher staffInquiryWebSocketPublisher;

	@Mock
	private WebSocketEventPublisher webSocketEventPublisher;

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
		assertThat(payloadCaptor.getValue().message()).isEqualTo("response");
	}

	@Test
	@DisplayName("tablet chat message event delegates to tablet WebSocket publisher")
	void publishTabletChatMessageCreated_delegatesToTabletPublisher() {
		publisher.publishTabletChatMessageCreated(TABLET_ID, 3001L, 11001L, "USER", "content");

		ArgumentCaptor<TabletChatMessageEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(TabletChatMessageEventPayload.class);
		verify(tabletWebSocketPublisher).chatMessageCreated(eq(TABLET_ID), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().chatMessageId()).isEqualTo(11001L);
		assertThat(payloadCaptor.getValue().speaker()).isEqualTo("USER");
		assertThat(payloadCaptor.getValue().text()).isEqualTo("content");
	}

	@Test
	@DisplayName("session chat message event delegates to tablet session WebSocket publisher")
	void publishSessionChatMessage_delegatesToTabletPublisher() {
		OffsetDateTime createdAt = OffsetDateTime.parse("2026-05-07T09:00:00+09:00");

		publisher.publishSessionChatMessage(
			TABLET_ID,
			3001L,
			11001L,
			"AI",
			"content",
			"INFO_REQUEST",
			null,
			createdAt
		);

		ArgumentCaptor<SessionChatMessageEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(SessionChatMessageEventPayload.class);
		verify(tabletWebSocketPublisher).publishSessionChatMessage(eq(TABLET_ID), eq(3001L), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().sessionId()).isEqualTo(3001L);
		assertThat(payloadCaptor.getValue().chatMessageId()).isEqualTo(11001L);
		assertThat(payloadCaptor.getValue().speaker()).isEqualTo("AI");
		assertThat(payloadCaptor.getValue().text()).isEqualTo("content");
		assertThat(payloadCaptor.getValue().intent()).isEqualTo("INFO_REQUEST");
		assertThat(payloadCaptor.getValue().missionId()).isNull();
		assertThat(payloadCaptor.getValue().createdAt()).isEqualTo(createdAt);
	}

	@Test
	@DisplayName("tablet mission created event delegates to tablet WebSocket publisher")
	void publishTabletMissionCreated_delegatesToTabletPublisher() {
		publisher.publishTabletMissionCreated(
			TABLET_ID,
			MISSION_ID,
			7001L,
			3001L,
			"ROBOT_ACTION",
			"DELIVER_OBJECT",
			MissionStatus.READY
		);

		ArgumentCaptor<MissionCreatedEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(MissionCreatedEventPayload.class);
		verify(tabletWebSocketPublisher).missionCreated(eq(TABLET_ID), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().missionId()).isEqualTo(MISSION_ID);
		assertThat(payloadCaptor.getValue().taskType()).isEqualTo("ROBOT_ACTION");
		assertThat(payloadCaptor.getValue().intent()).isEqualTo("DELIVER_OBJECT");
		assertThat(payloadCaptor.getValue().missionStatus()).isEqualTo(MissionStatus.READY);
	}

	@Test
	@DisplayName("tablet confirmation required event delegates to tablet WebSocket publisher")
	void publishTabletConfirmationRequired_delegatesToTabletPublisher() {
		publisher.publishTabletConfirmationRequired(TABLET_ID, 7001L, 3001L, 11001L, "물을 가져다드릴까요?", "DELIVER_OBJECT");

		ArgumentCaptor<ConfirmationRequiredEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(ConfirmationRequiredEventPayload.class);
		verify(tabletWebSocketPublisher).confirmationRequired(eq(TABLET_ID), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().requestId()).isEqualTo(7001L);
		assertThat(payloadCaptor.getValue().sessionId()).isEqualTo(3001L);
		assertThat(payloadCaptor.getValue().chatMessageId()).isEqualTo(11001L);
		assertThat(payloadCaptor.getValue().message()).isEqualTo("물을 가져다드릴까요?");
		assertThat(payloadCaptor.getValue().intent()).isEqualTo("DELIVER_OBJECT");
		assertThat(payloadCaptor.getValue().confirmationRequired()).isTrue();
	}

	@Test
	@DisplayName("session confirmation required event delegates to tablet session WebSocket publisher")
	void publishSessionConfirmationRequired_delegatesToTabletPublisher() {
		OffsetDateTime createdAt = OffsetDateTime.parse("2026-05-07T09:00:00+09:00");

		publisher.publishSessionConfirmationRequired(
			TABLET_ID,
			3001L,
			"AI",
			"Which drink would you like?",
			"DELIVER_OBJECT",
			null,
			true,
			createdAt
		);

		ArgumentCaptor<SessionConfirmationRequiredEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(SessionConfirmationRequiredEventPayload.class);
		verify(tabletWebSocketPublisher).publishSessionConfirmationRequired(eq(TABLET_ID), eq(3001L), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().sessionId()).isEqualTo(3001L);
		assertThat(payloadCaptor.getValue().message().speaker()).isEqualTo("AI");
		assertThat(payloadCaptor.getValue().message().text()).isEqualTo("Which drink would you like?");
		assertThat(payloadCaptor.getValue().intent()).isEqualTo("DELIVER_OBJECT");
		assertThat(payloadCaptor.getValue().missionStatus()).isNull();
		assertThat(payloadCaptor.getValue().requiresConfirmation()).isTrue();
		assertThat(payloadCaptor.getValue().createdAt()).isEqualTo(createdAt);
	}

	@Test
	@DisplayName("NURSE_CALL_CREATED event delegates to tablet and staff WebSocket publishers")
	void publishNurseCallEvent_created_delegatesToTabletAndStaffPublishers() {
		NurseCallEvent event = new NurseCallEvent(
			WebSocketEventType.NURSE_CALL_CREATED.name(),
			TABLET_ID,
			9001L,
			MISSION_ID,
			7001L,
			3001L,
			101L,
			10L,
			"R101",
			NurseCallStatus.PENDING,
			NurseCallPriority.EMERGENCY,
			OffsetDateTime.parse("2026-05-07T09:00:00+09:00"),
			null,
			null,
			true,
			"간호사 호출이 생성되었습니다."
		);

		publisher.publishNurseCallEvent(event);

		ArgumentCaptor<NurseCallEventPayload> tabletPayloadCaptor = ArgumentCaptor.forClass(NurseCallEventPayload.class);
		verify(tabletWebSocketPublisher).nurseCallCreated(eq(TABLET_ID), tabletPayloadCaptor.capture());
		assertThat(tabletPayloadCaptor.getValue().nurseCallId()).isEqualTo(9001L);

		ArgumentCaptor<NurseCallCreatedEventPayload> staffPayloadCaptor = ArgumentCaptor.forClass(NurseCallCreatedEventPayload.class);
		verify(staffNurseCallWebSocketPublisher).publishCreated(staffPayloadCaptor.capture());
		assertThat(staffPayloadCaptor.getValue().nurseCallId()).isEqualTo(9001L);
		assertThat(staffPayloadCaptor.getValue().bedStationId()).isEqualTo(10L);
		assertThat(staffPayloadCaptor.getValue().roomCode()).isEqualTo("R101");
	}

	@Test
	@DisplayName("NURSE_CALL_STATUS_CHANGED event delegates to tablet, detailed, and staff WebSocket publishers")
	void publishNurseCallEvent_statusChanged_delegatesToMultiplePublishers() {
		NurseCallEvent event = new NurseCallEvent(
			WebSocketEventType.NURSE_CALL_STATUS_CHANGED.name(),
			TABLET_ID,
			9001L,
			MISSION_ID,
			7001L,
			3001L,
			101L,
			10L,
			"R101",
			NurseCallStatus.RESOLVED,
			NurseCallPriority.HIGH,
			OffsetDateTime.parse("2026-05-07T09:00:00+09:00"),
			OffsetDateTime.parse("2026-05-07T09:05:00+09:00"),
			50L,
			false,
			"간호사 호출 상태가 변경되었습니다."
		);

		publisher.publishNurseCallEvent(event);

		verify(tabletWebSocketPublisher).nurseCallStatusChanged(eq(TABLET_ID), any(NurseCallEventPayload.class));
		verify(nurseCallWebSocketPublisher).nurseCallStatusChanged(eq(TABLET_ID), eq(9001L), any(NurseCallEventPayload.class));
		
		ArgumentCaptor<NurseCallStatusChangedEventPayload> staffPayloadCaptor = ArgumentCaptor.forClass(NurseCallStatusChangedEventPayload.class);
		verify(staffNurseCallWebSocketPublisher).publishStatusChanged(staffPayloadCaptor.capture());
		assertThat(staffPayloadCaptor.getValue().nurseCallId()).isEqualTo(9001L);
		assertThat(staffPayloadCaptor.getValue().nurseCallStatus()).isEqualTo(NurseCallStatus.RESOLVED);
		assertThat(staffPayloadCaptor.getValue().resolvedBy()).isEqualTo(50L);
	}

	@Test
	@DisplayName("NURSE_CALL_STATUS_UPDATED event delegates to nurse call WebSocket publisher")
	void publishNurseCallEvent_statusUpdated_delegatesToNurseCallPublisher() {
		NurseCallEvent event = new NurseCallEvent(
			"NURSE_CALL_STATUS_UPDATED",
			TABLET_ID,
			9001L,
			MISSION_ID,
			7001L,
			3001L,
			101L,
			10L,
			"R101",
			NurseCallStatus.IN_PROGRESS,
			NurseCallPriority.NORMAL,
			OffsetDateTime.parse("2026-05-07T09:00:00+09:00"),
			null,
			null,
			true,
			"간호사 호출 상태가 변경되었습니다."
		);

		publisher.publishNurseCallEvent(event);

		verify(nurseCallWebSocketPublisher).nurseCallStatusUpdated(eq(TABLET_ID), eq(9001L), any(NurseCallEventPayload.class));
	}

	@Test
	@DisplayName("INQUIRY_SAVED event delegates to tablet WebSocket publisher")
	void publishInquiryEvent_saved_delegatesToTabletPublisher() {
		InquiryEvent event = new InquiryEvent(
			WebSocketEventType.INQUIRY_SAVED.name(),
			TABLET_ID,
			3001L,
			101L,
			10L,
			"R101",
			"문의 내용",
			InquiryCategory.OTHER,
			InquiryStatus.PENDING,
			null,
			null,
			OffsetDateTime.now(),
			null,
			"문의가 저장되었습니다."
		);

		publisher.publishInquiryEvent(event);

		ArgumentCaptor<PatientInquiryEventPayload> payloadCaptor =
			ArgumentCaptor.forClass(PatientInquiryEventPayload.class);
		verify(tabletWebSocketPublisher).inquirySaved(eq(TABLET_ID), payloadCaptor.capture());
		assertThat(payloadCaptor.getValue().patientInquiryId()).isEqualTo(3001L);
		assertThat(payloadCaptor.getValue().inquiryStatus()).isEqualTo(InquiryStatus.PENDING);
		assertThat(payloadCaptor.getValue().message()).isEqualTo("문의가 저장되었습니다.");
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
		WebSocketEventPublisher eventPublisher = new WebSocketEventPublisher(messagingTemplate, flattener);
		WebSocketRealtimePublisher realtimePublisher = new WebSocketRealtimePublisher(
			new MissionWebSocketPublisher(eventPublisher),
			new TabletWebSocketPublisher(eventPublisher),
			new NurseCallWebSocketPublisher(eventPublisher),
			new StaffNurseCallWebSocketPublisher(eventPublisher),
			new StaffInquiryWebSocketPublisher(eventPublisher),
			eventPublisher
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
