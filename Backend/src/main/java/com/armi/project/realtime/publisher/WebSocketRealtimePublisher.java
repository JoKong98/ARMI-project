package com.armi.project.realtime.publisher;

import java.time.OffsetDateTime;

import org.springframework.stereotype.Component;

import com.armi.project.common.websocket.dto.payload.NurseCallCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.NurseCallStatusChangedEventPayload;
import com.armi.project.common.websocket.publisher.StaffNurseCallWebSocketPublisher;
import com.armi.project.common.websocket.publisher.StaffInquiryWebSocketPublisher;
import com.armi.project.common.websocket.dto.payload.InquiryCreatedEventPayload;
import com.armi.project.common.websocket.dto.payload.InquiryStatusChangedEventPayload;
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
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
import com.armi.project.common.websocket.publisher.TabletWebSocketPublisher;
import com.armi.project.common.websocket.publisher.NurseCallWebSocketPublisher;
import com.armi.project.common.websocket.publisher.WebSocketEventPublisher;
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
	private final NurseCallWebSocketPublisher nurseCallWebSocketPublisher;
	private final StaffNurseCallWebSocketPublisher staffNurseCallWebSocketPublisher;
	private final StaffInquiryWebSocketPublisher staffInquiryWebSocketPublisher;
	private final WebSocketEventPublisher webSocketEventPublisher;

	@Override
	public void publishTabletRequestReceived(String tabletId, Long requestId, Long sessionId, String requestStatus) {
		tabletWebSocketPublisher.requestReceived(
			tabletId,
			new TabletRequestEventPayload(tabletId, requestId, sessionId, requestStatus)
		);
	}

	@Override
	public void publishTabletAiResponse(String tabletId, Long requestId, Long sessionId, String responseText) {
		tabletWebSocketPublisher.aiResponse(
			tabletId,
			new TabletAiResponseEventPayload(tabletId, requestId, sessionId, responseText)
		);
	}

	@Override
	public void publishTabletChatMessageCreated(
		String tabletId,
		Long sessionId,
		Long chatMessageId,
		String senderType,
		String content
	) {
		tabletWebSocketPublisher.chatMessageCreated(
			tabletId,
			new TabletChatMessageEventPayload(tabletId, sessionId, chatMessageId, senderType, content)
		);
	}

	@Override
	public void publishSessionChatMessage(
		String tabletId,
		Long sessionId,
		Long chatMessageId,
		String speaker,
		String text,
		String intent,
		Long missionId,
		OffsetDateTime createdAt
	) {
		tabletWebSocketPublisher.publishSessionChatMessage(
			tabletId,
			sessionId,
			new SessionChatMessageEventPayload(sessionId, chatMessageId, speaker, text, intent, missionId, createdAt)
		);
	}

	@Override
	public void publishTabletMissionCreated(
		String tabletId,
		Long missionId,
		Long requestId,
		Long sessionId,
		String taskType,
		String intent,
		MissionStatus missionStatus
	) {
		tabletWebSocketPublisher.missionCreated(
			tabletId,
			new MissionCreatedEventPayload(
				missionId,
				requestId,
				sessionId,
				tabletId,
				taskType,
				intent,
				missionStatus,
				"미션이 생성되었습니다."
			)
		);
	}

	@Override
	public void publishTabletConfirmationRequired(
		String tabletId,
		Long requestId,
		Long sessionId,
		Long chatMessageId,
		String message,
		String intent
	) {
		tabletWebSocketPublisher.confirmationRequired(
			tabletId,
			new ConfirmationRequiredEventPayload(sessionId, requestId, chatMessageId, message, intent, true)
		);
	}

	@Override
	public void publishSessionConfirmationRequired(
		String tabletId,
		Long sessionId,
		String speaker,
		String text,
		String intent,
		String missionStatus,
		Boolean requiresConfirmation,
		OffsetDateTime createdAt
	) {
		tabletWebSocketPublisher.publishSessionConfirmationRequired(
			tabletId,
			sessionId,
			new SessionConfirmationRequiredEventPayload(
				sessionId,
				new SessionConfirmationRequiredEventPayload.Message(speaker, text),
				intent,
				missionStatus,
				requiresConfirmation,
				createdAt
			)
		);
	}

	@Override
	public void publishTabletSafetyStop(
		String tabletId,
		Long missionId,
		String robotId,
		String taskStatus,
		String statusMessage,
		String errorCode
	) {
		tabletWebSocketPublisher.safetyStop(
			tabletId,
			new SafetyStopEventPayload(missionId, robotId, taskStatus, statusMessage, errorCode)
		);
	}

	@Override
	public void publishTabletError(String tabletId, Long requestId, Long sessionId, String message) {
		tabletWebSocketPublisher.error(
			tabletId,
			new TabletEvent(
				WebSocketEventType.ERROR.name(),
				null,
				requestId,
				sessionId,
				tabletId,
				null,
				null,
				message,
				OffsetDateTime.now()
			)
		);
	}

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
		WebSocketEventType type = event == null ? null : resolveEventType(event.eventType());
		if (type == null || event.tabletId() == null) {
			return;
		}

		NurseCallEventPayload tabletPayload = new NurseCallEventPayload(
			event.nurseCallId(),
			event.missionId(),
			event.requestId(),
			event.sessionId(),
			event.patientId(),
			event.nurseCallStatus(),
			event.priority(),
			event.createdAt(),
			event.resolvedAt(),
			event.cancelEnabled(),
			event.message()
		);

		if (type == WebSocketEventType.NURSE_CALL_CREATED) {
			// 1. 태블릿 채널
			tabletWebSocketPublisher.nurseCallCreated(event.tabletId(), tabletPayload);
			// 2. 의료진 호출 채널
			staffNurseCallWebSocketPublisher.publishCreated(new NurseCallCreatedEventPayload(
				event.nurseCallId(),
				event.patientId(),
				event.bedStationId(),
				event.roomCode(),
				event.priority()
			));
			return;
		}

		if (type == WebSocketEventType.NURSE_CALL_STATUS_CHANGED) {
			// 1. 공통 태블릿 채널
			tabletWebSocketPublisher.nurseCallStatusChanged(event.tabletId(), tabletPayload);
			// 2. 호출 상세 채널
			nurseCallWebSocketPublisher.nurseCallStatusChanged(event.tabletId(), event.nurseCallId(), tabletPayload);
			// 3. 의료진 호출 채널
			staffNurseCallWebSocketPublisher.publishStatusChanged(new NurseCallStatusChangedEventPayload(
				event.nurseCallId(),
				event.nurseCallStatus(),
				event.resolvedBy(),
				event.resolvedAt()
			));
			return;
		}

		if (type == WebSocketEventType.NURSE_CALL_STATUS_UPDATED) {
			nurseCallWebSocketPublisher.nurseCallStatusUpdated(event.tabletId(), event.nurseCallId(), tabletPayload);
		}
	}

	@Override
	public void publishInquiryEvent(InquiryEvent event) {
		WebSocketEventType type = event == null ? null : resolveEventType(event.eventType());
		if (type == null || event.tabletId() == null) {
			return;
		}

		if (type == WebSocketEventType.INQUIRY_CREATED || type == WebSocketEventType.INQUIRY_SAVED) {
			tabletWebSocketPublisher.inquirySaved(
				event.tabletId(),
				new PatientInquiryEventPayload(event.patientInquiryId(), event.inquiryStatus(), event.message())
			);
			
			staffInquiryWebSocketPublisher.inquiryCreated(new InquiryCreatedEventPayload(
				event.patientInquiryId(),
				event.patientId(),
				event.bedStationId(),
				event.roomCode(),
				event.content(),
				event.category(),
				event.inquiryStatus(),
				event.createdAt()
			));
			return;
		}

		if (type == WebSocketEventType.INQUIRY_STATUS_CHANGED) {
			tabletWebSocketPublisher.inquiryStatusChanged(
				event.tabletId(),
				new PatientInquiryEventPayload(event.patientInquiryId(), event.inquiryStatus(), event.message())
			);
			
			staffInquiryWebSocketPublisher.inquiryStatusChanged(new InquiryStatusChangedEventPayload(
				event.patientInquiryId(),
				event.patientId(),
				event.bedStationId(),
				event.roomCode(),
				event.content(),
				event.category(),
				event.inquiryStatus(),
				event.resolvedBy(),
				event.resolvedAt(),
				event.updatedAt()
			));
			return;
		}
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
