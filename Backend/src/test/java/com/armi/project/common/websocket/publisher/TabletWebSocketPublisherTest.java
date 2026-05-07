package com.armi.project.common.websocket.publisher;

import java.time.OffsetDateTime;

import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionEventPayload;
import com.armi.project.common.websocket.dto.payload.NurseCallEventPayload;
import com.armi.project.common.websocket.dto.payload.PatientInquiryEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletAiResponseEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletChatMessageEventPayload;
import com.armi.project.common.websocket.dto.payload.TabletRequestEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class TabletWebSocketPublisherTest {

	private static final String TABLET_ID = "TAB-01";
	private static final String TABLET_DESTINATION = "/topic/tablets/TAB-01";

	@InjectMocks
	private TabletWebSocketPublisher publisher;

	@Mock
	private WebSocketEventPublisher webSocketEventPublisher;

	@Test
	@DisplayName("requestReceived는 tablet channel로 REQUEST_RECEIVED 이벤트를 발행한다")
	void requestReceived_publishesRequestReceivedEvent() {
		TabletRequestEventPayload payload = new TabletRequestEventPayload(TABLET_ID, 1L, 2L, "message");

		publisher.requestReceived(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.REQUEST_RECEIVED, payload);
	}

	@Test
	@DisplayName("aiResponse는 tablet channel로 AI_RESPONSE 이벤트를 발행한다")
	void aiResponse_publishesAiResponseEvent() {
		TabletAiResponseEventPayload payload = new TabletAiResponseEventPayload(TABLET_ID, 1L, 2L, "response");

		publisher.aiResponse(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.AI_RESPONSE, payload);
	}

	@Test
	@DisplayName("chatMessageCreated는 tablet channel로 CHAT_MESSAGE_CREATED 이벤트를 발행한다")
	void chatMessageCreated_publishesChatMessageCreatedEvent() {
		TabletChatMessageEventPayload payload = new TabletChatMessageEventPayload(TABLET_ID, 2L, 3L, "USER", "content");

		publisher.chatMessageCreated(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.CHAT_MESSAGE_CREATED, payload);
	}

	@Test
	@DisplayName("missionCreated는 tablet channel로 MISSION_CREATED 이벤트를 발행한다")
	void missionCreated_publishesMissionCreatedEvent() {
		MissionCreatedEventPayload payload = new MissionCreatedEventPayload(
			1L,
			2L,
			3L,
			TABLET_ID,
			"DELIVER_OBJECT",
			MissionStatus.READY,
			"created"
		);

		publisher.missionCreated(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.MISSION_CREATED, payload);
	}

	@Test
	@DisplayName("safetyStop은 tablet channel로 SAFETY_STOP 이벤트를 발행한다")
	void safetyStop_publishesSafetyStopEvent() {
		SafetyStopEventPayload payload = new SafetyStopEventPayload(
			1L,
			"ROBOT-01",
			"SAFETY_STOP",
			"stopped",
			"ESTOP_TRIGGERED"
		);

		publisher.safetyStop(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.SAFETY_STOP, payload);
	}

	@Test
	@DisplayName("missionProgress는 tablet channel로 MISSION_PROGRESS 이벤트를 발행한다")
	void missionProgress_publishesMissionProgressEvent() {
		MissionEventPayload payload = missionPayload(MissionStatus.IN_PROGRESS);

		publisher.missionProgress(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.MISSION_PROGRESS, payload);
	}

	@Test
	@DisplayName("missionCompleted는 tablet channel로 MISSION_COMPLETED 이벤트를 발행한다")
	void missionCompleted_publishesMissionCompletedEvent() {
		MissionEventPayload payload = missionPayload(MissionStatus.COMPLETED);

		publisher.missionCompleted(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.MISSION_COMPLETED, payload);
	}

	@Test
	@DisplayName("missionFailed는 tablet channel로 MISSION_FAILED 이벤트를 발행한다")
	void missionFailed_publishesMissionFailedEvent() {
		MissionEventPayload payload = missionPayload(MissionStatus.FAILED);

		publisher.missionFailed(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.MISSION_FAILED, payload);
	}

	@Test
	@DisplayName("missionCanceled는 tablet channel로 MISSION_CANCELED 이벤트를 발행한다")
	void missionCanceled_publishesMissionCanceledEvent() {
		MissionCanceledEventPayload payload = new MissionCanceledEventPayload(
			1L,
			2L,
			3L,
			TABLET_ID,
			MissionStatus.CANCELED,
			"user cancel",
			"canceled",
			OffsetDateTime.now()
		);

		publisher.missionCanceled(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.MISSION_CANCELED, payload);
	}

	@Test
	@DisplayName("nurseCallCreated는 tablet channel로 NURSE_CALL_CREATED 이벤트를 발행한다")
	void nurseCallCreated_publishesNurseCallCreatedEvent() {
		NurseCallEventPayload payload = new NurseCallEventPayload(1L, TABLET_ID, 2L, NurseCallStatus.PENDING, "created");

		publisher.nurseCallCreated(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.NURSE_CALL_CREATED, payload);
	}

	@Test
	@DisplayName("nurseCallStatusChanged는 tablet channel로 NURSE_CALL_STATUS_CHANGED 이벤트를 발행한다")
	void nurseCallStatusChanged_publishesNurseCallStatusChangedEvent() {
		NurseCallEventPayload payload = new NurseCallEventPayload(1L, TABLET_ID, 2L, NurseCallStatus.RESOLVED, "done");

		publisher.nurseCallStatusChanged(TABLET_ID, payload);

		verify(webSocketEventPublisher)
			.publish(TABLET_DESTINATION, WebSocketEventType.NURSE_CALL_STATUS_CHANGED, payload);
	}

	@Test
	@DisplayName("inquirySaved는 tablet channel로 INQUIRY_SAVED 이벤트를 발행한다")
	void inquirySaved_publishesInquirySavedEvent() {
		PatientInquiryEventPayload payload = new PatientInquiryEventPayload(
			1L,
			TABLET_ID,
			2L,
			InquiryStatus.PENDING,
			"saved"
		);

		publisher.inquirySaved(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.INQUIRY_SAVED, payload);
	}

	@Test
	@DisplayName("error는 tablet channel로 ERROR 이벤트를 발행한다")
	void error_publishesErrorEvent() {
		String payload = "error";

		publisher.error(TABLET_ID, payload);

		verify(webSocketEventPublisher).publish(TABLET_DESTINATION, WebSocketEventType.ERROR, payload);
	}

	private MissionEventPayload missionPayload(MissionStatus missionStatus) {
		return new MissionEventPayload(1L, "ROBOT-01", missionStatus, 50, "message");
	}
}
