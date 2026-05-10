package com.armi.project.common.websocket.publisher;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.time.OffsetDateTime;
import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.messaging.simp.SimpMessagingTemplate;

import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.dto.payload.ConfirmationRequiredEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.NurseCallEventPayload;
import com.armi.project.common.websocket.dto.payload.PatientInquiryEventPayload;
import com.armi.project.common.websocket.dto.payload.SessionChatMessageEventPayload;
import com.armi.project.common.websocket.dto.payload.SessionConfirmationRequiredEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletAiResponseEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletChatMessageEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletRequestEventPayload;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.fasterxml.jackson.databind.ObjectMapper;

class TabletWebSocketPublisherTest {

	private static final String TABLET_ID = "TAB-01";
	private static final String TABLET_DESTINATION = "/topic/tablets/TAB-01";
	private static final String TABLET_SESSION_DESTINATION = "/topic/tablets/TAB-01/sessions/3001";

	private TabletWebSocketPublisher publisher;
	private SimpMessagingTemplate messagingTemplate;

	@BeforeEach
	void setUp() {
		messagingTemplate = mock(SimpMessagingTemplate.class);
		WebSocketEventPublisher webSocketEventPublisher = new WebSocketEventPublisher(
			messagingTemplate,
			new WebSocketPayloadFlattener(new ObjectMapper().findAndRegisterModules())
		);
		publisher = new TabletWebSocketPublisher(webSocketEventPublisher);
	}

	@Test
	@DisplayName("REQUEST_RECEIVED는 tablet channel로 flat payload를 발행한다")
	void requestReceived_publishesFlatPayload() {
		publisher.requestReceived(TABLET_ID, new TabletRequestEventPayload(TABLET_ID, 1L, 2L, "RECEIVED"));

		assertThat(capturePublishedPayload())
			.containsEntry("type", "REQUEST_RECEIVED")
			.containsEntry("requestId", 1L)
			.containsEntry("sessionId", 2L)
			.containsEntry("requestStatus", "RECEIVED")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt");
	}

	@Test
	@DisplayName("CHAT_MESSAGE_CREATED는 tablet channel로 flat payload를 발행한다")
	void chatMessageCreated_publishesFlatPayload() {
		publisher.chatMessageCreated(TABLET_ID, new TabletChatMessageEventPayload(TABLET_ID, 2L, 3L, "USER", "content"));

		assertThat(capturePublishedPayload())
			.containsEntry("type", "CHAT_MESSAGE_CREATED")
			.containsEntry("sessionId", 2L)
			.containsEntry("chatMessageId", 3L)
			.containsEntry("speaker", "USER")
			.containsEntry("text", "content")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt");
	}

	@Test
	@DisplayName("CHAT_MESSAGE_CREATED publishes to tablet session channel")
	void publishSessionChatMessage_publishesToTabletSessionChannel() {
		OffsetDateTime createdAt = OffsetDateTime.parse("2026-05-07T09:00:00+09:00");

		publisher.publishSessionChatMessage(
			TABLET_ID,
			3001L,
			new SessionChatMessageEventPayload(3001L, 11001L, "AI", "content", "INFO_REQUEST", null, createdAt)
		);

		assertThat(capturePublishedPayload(TABLET_SESSION_DESTINATION))
			.containsEntry("type", "CHAT_MESSAGE_CREATED")
			.containsEntry("sessionId", 3001L)
			.containsEntry("chatMessageId", 11001L)
			.containsEntry("speaker", "AI")
			.containsEntry("text", "content")
			.containsEntry("intent", "INFO_REQUEST")
			.containsEntry("missionId", null)
			.containsEntry("createdAt", createdAt)
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt");
	}

	@Test
	@DisplayName("AI_RESPONSE는 tablet channel로 flat payload를 발행한다")
	void aiResponse_publishesFlatPayload() {
		publisher.aiResponse(TABLET_ID, new TabletAiResponseEventPayload(TABLET_ID, 1L, 2L, "response"));

		assertThat(capturePublishedPayload())
			.containsEntry("type", "AI_RESPONSE")
			.containsEntry("requestId", 1L)
			.containsEntry("sessionId", 2L)
			.containsEntry("message", "response")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt");
	}

	@Test
	@DisplayName("MISSION_CREATED는 tablet channel로 flat payload를 발행한다")
	void missionCreated_publishesFlatPayload() {
		publisher.missionCreated(TABLET_ID, new MissionCreatedEventPayload(
			1L,
			2L,
			3L,
			TABLET_ID,
			"ROBOT_ACTION",
			"DELIVER_OBJECT",
			MissionStatus.READY,
			"created"
		));

		assertThat(capturePublishedPayload())
			.containsEntry("type", "MISSION_CREATED")
			.containsEntry("missionId", 1L)
			.containsEntry("requestId", 2L)
			.containsEntry("sessionId", 3L)
			.containsEntry("taskType", "ROBOT_ACTION")
			.containsEntry("intent", "DELIVER_OBJECT")
			.containsEntry("missionStatus", "READY")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt");
	}

	@Test
	@DisplayName("CONFIRMATION_REQUIRED??tablet channel濡?flat payload瑜?諛쒗뻾?쒕떎")
	void confirmationRequired_publishesFlatPayload() {
		publisher.confirmationRequired(
			TABLET_ID,
			new ConfirmationRequiredEventPayload(2L, 1L, 3L, "물을 가져다드릴까요?", "DELIVER_OBJECT", true)
		);

		assertThat(capturePublishedPayload())
			.containsEntry("type", "CONFIRMATION_REQUIRED")
			.containsEntry("sessionId", 2L)
			.containsEntry("requestId", 1L)
			.containsEntry("chatMessageId", 3L)
			.containsEntry("message", "물을 가져다드릴까요?")
			.containsEntry("intent", "DELIVER_OBJECT")
			.containsEntry("confirmationRequired", true)
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt", "missionStatus");
	}

	@Test
	@DisplayName("CONFIRMATION_REQUIRED publishes to tablet session channel")
	void publishSessionConfirmationRequired_publishesToTabletSessionChannel() {
		OffsetDateTime createdAt = OffsetDateTime.parse("2026-05-07T09:00:00+09:00");

		publisher.publishSessionConfirmationRequired(
			TABLET_ID,
			3001L,
			new SessionConfirmationRequiredEventPayload(
				3001L,
				new SessionConfirmationRequiredEventPayload.Message("AI", "Which drink would you like?"),
				"DELIVER_OBJECT",
				null,
				true,
				createdAt
			)
		);

		assertThat(capturePublishedPayload(TABLET_SESSION_DESTINATION))
			.containsEntry("type", "CONFIRMATION_REQUIRED")
			.containsEntry("sessionId", 3001L)
			.containsEntry("message", Map.of("speaker", "AI", "text", "Which drink would you like?"))
			.containsEntry("intent", "DELIVER_OBJECT")
			.containsEntry("missionStatus", null)
			.containsEntry("requiresConfirmation", true)
			.containsEntry("createdAt", createdAt)
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt");
	}

	@Test
	@DisplayName("MISSION_CANCELED는 tablet channel로 flat payload를 발행한다")
	void missionCanceled_publishesFlatPayload() {
		publisher.missionCanceled(TABLET_ID, new MissionCanceledEventPayload(
			1L,
			2L,
			3L,
			TABLET_ID,
			MissionStatus.CANCELED,
			"user cancel",
			"canceled",
			OffsetDateTime.parse("2026-05-07T09:00:00+09:00")
		));

		assertThat(capturePublishedPayload())
			.containsEntry("type", "MISSION_CANCELED")
			.containsEntry("missionId", 1L)
			.containsEntry("missionStatus", "CANCELED")
			.containsEntry("message", "canceled")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt");
	}

	@Test
	@DisplayName("NURSE_CALL_CREATED는 tablet channel로 flat payload를 발행한다")
	void nurseCallCreated_publishesFlatPayload() {
		publisher.nurseCallCreated(TABLET_ID, new NurseCallEventPayload(
			9001L,
			5001L,
			7001L,
			3001L,
			101L,
			NurseCallStatus.PENDING,
			NurseCallPriority.EMERGENCY,
			OffsetDateTime.parse("2026-05-07T09:00:00+09:00"),
			null,
			true,
			"간호사 호출이 생성되었습니다."
		));

		assertThat(capturePublishedPayload())
			.containsEntry("type", "NURSE_CALL_CREATED")
			.containsEntry("nurseCallId", 9001L)
			.containsEntry("missionId", 5001L)
			.containsEntry("requestId", 7001L)
			.containsEntry("sessionId", 3001L)
			.containsEntry("patientId", 101L)
			.containsEntry("nurseCallStatus", "PENDING")
			.containsEntry("priority", "EMERGENCY")
			.containsEntry("cancelEnabled", true)
			.containsEntry("message", "간호사 호출이 생성되었습니다.")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt", "callId");
	}

	@Test
	@DisplayName("NURSE_CALL_STATUS_CHANGED는 tablet channel로 flat payload를 발행한다")
	void nurseCallStatusChanged_publishesFlatPayload() {
		publisher.nurseCallStatusChanged(TABLET_ID, new NurseCallEventPayload(
			9001L,
			5001L,
			7001L,
			3001L,
			101L,
			NurseCallStatus.RESOLVED,
			NurseCallPriority.HIGH,
			OffsetDateTime.parse("2026-05-07T09:00:00+09:00"),
			OffsetDateTime.parse("2026-05-07T09:05:00+09:00"),
			false,
			"간호사 호출 상태가 변경되었습니다."
		));

		assertThat(capturePublishedPayload())
			.containsEntry("type", "NURSE_CALL_STATUS_CHANGED")
			.containsEntry("nurseCallId", 9001L)
			.containsEntry("nurseCallStatus", "RESOLVED")
			.containsEntry("priority", "HIGH")
			.containsEntry("cancelEnabled", false)
			.containsEntry("message", "간호사 호출 상태가 변경되었습니다.")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt", "callId");
	}

	@Test
	@DisplayName("INQUIRY_SAVED는 tablet channel로 flat payload를 발행한다")
	void inquirySaved_publishesFlatPayload() {
		publisher.inquirySaved(TABLET_ID, new PatientInquiryEventPayload(3001L, com.armi.project.domain.patientinquiry.entity.InquiryStatus.PENDING, "문의가 저장되었습니다."));

		assertThat(capturePublishedPayload())
			.containsEntry("type", "INQUIRY_SAVED")
			.containsEntry("patientInquiryId", 3001L)
			.containsEntry("inquiryStatus", "PENDING")
			.containsEntry("message", "문의가 저장되었습니다.")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt", "inquiryId");
	}

	@Test
	@DisplayName("ERROR는 tablet channel로 flat payload를 발행한다")
	void error_publishesFlatPayload() {
		publisher.error(TABLET_ID, Map.of("code", "AGENT_FAILED", "message", "error"));

		assertThat(capturePublishedPayload())
			.containsEntry("type", "ERROR")
			.containsEntry("code", "AGENT_FAILED")
			.containsEntry("message", "error")
			.doesNotContainKeys("eventType", "payload", "data", "eventId", "occurredAt");
	}

	private Map<String, Object> capturePublishedPayload() {
		return capturePublishedPayload(TABLET_DESTINATION);
	}

	private Map<String, Object> capturePublishedPayload(String destination) {
		ArgumentCaptor<Map<String, Object>> captor = ArgumentCaptor.forClass(Map.class);
		verify(messagingTemplate).convertAndSend(eq(destination), captor.capture());
		return captor.getValue();
	}
}
