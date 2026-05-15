package com.armi.project.common.websocket.publisher;

import com.armi.project.common.websocket.destination.WebSocketDestinations;
import com.armi.project.common.websocket.dto.WebSocketEvent;
import com.armi.project.common.websocket.dto.payload.MissionCanceledEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionCompletedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionFailedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionProgressEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Component;

@Slf4j
@Component
@RequiredArgsConstructor
public class WebSocketEventPublisher {

	private final SimpMessagingTemplate messagingTemplate;
	private final WebSocketPayloadFlattener webSocketPayloadFlattener;

	public boolean publish(String destination, WebSocketEventType type, Object payload) {
		WebSocketEvent<Object> event = new WebSocketEvent<>(
			UUID.randomUUID().toString(),
			type,
			Instant.now(),
			payload
		);
		return publish(destination, event);
	}

	public boolean publish(String destination, WebSocketEvent<?> event) {
		try {
			Map<String, Object> flatPayload = webSocketPayloadFlattener.flatten(event);
			messagingTemplate.convertAndSend(destination, flatPayload);
			log.debug(
				"WebSocket 이벤트 발행 완료. destination={}, eventType={}, eventId={}",
				destination,
				extractEventType(event),
				extractEventId(event)
			);
			logMissionPayloadSummary(destination, extractEventType(event), event.payload());
			return true;
		} catch (RuntimeException e) {
			log.warn(
				"WebSocket 이벤트 발행 실패. destination={}, eventType={}, eventId={}",
				destination,
				extractEventType(event),
				extractEventId(event),
				e
			);
			return false;
		}
	}

	private void logMissionPayloadSummary(String destination, WebSocketEventType eventType, Object payload) {
		if (payload == null) {
			return;
		}

		if (payload instanceof MissionProgressEventPayload p) {
			log.debug("WebSocket mission payload. destination={}, eventType={}, missionId={}, controlRequestId={}, robotId={}, missionStatus={}, taskType={}, taskStatus={}, currentStep={}, progressPercent={}, message={}, errorCode={}, result={}, selectedLabel={}, selectedScore={}, timestampUnixMs={}, selectedPosition={}",
				destination, eventType, p.missionId(), p.controlRequestId(), p.robotId(), p.missionStatus(), p.taskType(), p.taskStatus(), p.currentStep(), p.progressPercent(), p.message(), p.errorCode(), p.result(), p.selectedLabel(), p.selectedScore(), p.timestampUnixMs(), formatPosition(p.selectedPosition()));
		} else if (payload instanceof MissionCompletedEventPayload p) {
			log.debug("WebSocket mission payload. destination={}, eventType={}, missionId={}, controlRequestId={}, robotId={}, missionStatus={}, taskType={}, taskStatus={}, currentStep={}, progressPercent={}, message={}, errorCode={}, result={}, selectedLabel={}, selectedScore={}, timestampUnixMs={}, selectedPosition={}",
				destination, eventType, p.missionId(), p.controlRequestId(), p.robotId(), p.missionStatus(), p.taskType(), p.taskStatus(), p.currentStep(), p.progressPercent(), p.message(), p.errorCode(), p.result(), p.selectedLabel(), p.selectedScore(), p.timestampUnixMs(), formatPosition(p.selectedPosition()));
		} else if (payload instanceof MissionFailedEventPayload p) {
			log.debug("WebSocket mission payload. destination={}, eventType={}, missionId={}, controlRequestId={}, robotId={}, missionStatus={}, taskType={}, taskStatus={}, currentStep={}, progressPercent={}, message={}, errorCode={}, result={}, selectedLabel={}, selectedScore={}, timestampUnixMs={}, selectedPosition={}",
				destination, eventType, p.missionId(), p.controlRequestId(), p.robotId(), p.missionStatus(), p.taskType(), p.taskStatus(), p.currentStep(), p.progressPercent(), p.message(), p.errorCode(), p.result(), p.selectedLabel(), p.selectedScore(), p.timestampUnixMs(), formatPosition(p.selectedPosition()));
		} else if (payload instanceof MissionCanceledEventPayload p) {
			log.debug("WebSocket mission payload. destination={}, eventType={}, missionId={}, controlRequestId={}, robotId={}, missionStatus={}, taskType={}, taskStatus={}, currentStep={}, progressPercent={}, message={}, errorCode={}, result={}, selectedLabel={}, selectedScore={}, timestampUnixMs={}, selectedPosition={}",
				destination, eventType, p.missionId(), p.controlRequestId(), p.robotId(), p.missionStatus(), p.taskType(), p.taskStatus(), p.currentStep(), p.progressPercent(), p.message(), p.errorCode(), p.result(), p.selectedLabel(), p.selectedScore(), p.timestampUnixMs(), formatPosition(p.selectedPosition()));
		} else if (payload instanceof SafetyStopEventPayload p) {
			log.debug("WebSocket mission payload. destination={}, eventType={}, missionId={}, controlRequestId={}, robotId={}, missionStatus={}, taskType={}, taskStatus={}, currentStep={}, progressPercent={}, message={}, errorCode={}, result={}, selectedLabel={}, selectedScore={}, timestampUnixMs={}, selectedPosition={}",
				destination, eventType, p.missionId(), p.controlRequestId(), p.robotId(), p.missionStatus(), p.taskType(), p.taskStatus(), p.currentStep(), p.progressPercent(), p.message(), p.errorCode(), p.result(), p.selectedLabel(), p.selectedScore(), p.timestampUnixMs(), formatPosition(p.selectedPosition()));
		}
	}

	private String formatPosition(com.armi.project.controlpc.dto.PointCommand pos) {
		if (pos == null) {
			return "null";
		}
		return String.format("{x=%s, y=%s, z=%s}", pos.x(), pos.y(), pos.z());
	}

	public boolean publishFlat(String destination, WebSocketEventType type, Object payload) {
		WebSocketEvent<Object> event = new WebSocketEvent<>(
			UUID.randomUUID().toString(),
			type,
			Instant.now(),
			payload
		);
		try {
			Map<String, Object> flatPayload = webSocketPayloadFlattener.flatten(event);
			messagingTemplate.convertAndSend(destination, flatPayload);
			log.debug(
				"WebSocket 이벤트 발행 완료. destination={}, eventType={}, eventId={}",
				destination,
				type,
				event.eventId()
			);
			logMissionPayloadSummary(destination, type, payload);
			return true;
		} catch (RuntimeException e) {
			log.warn(
				"WebSocket flat 이벤트 발행 실패. destination={}, eventType={}, eventId={}",
				destination,
				type,
				event.eventId(),
				e
			);
			return false;
		}
	}

	public boolean publishToTablet(String tabletId, WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.tablet(tabletId), event);
	}

	public boolean publishToMission(Long missionId, WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.mission(missionId), event);
	}

	public boolean publishToStaffNurseCalls(WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.staffNurseCalls(), event);
	}

	public boolean publishToStaffNurseCalls(WebSocketEventType type, Object payload) {
		return publishFlat(WebSocketDestinations.staffNurseCalls(), type, payload);
	}

	public boolean publishToStaffInquiries(WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.staffInquiries(), event);
	}

	public boolean publishToStaffInquiries(WebSocketEventType type, Object payload) {
		return publishFlat(WebSocketDestinations.staffInquiries(), type, payload);
	}

	public boolean publishToStaffRobots(WebSocketEvent<?> event) {
		return publish(WebSocketDestinations.staffRobots(), event);
	}

	public boolean publishToStaffRobots(WebSocketEventType type, Object payload) {
		return publishFlat(WebSocketDestinations.staffRobots(), type, payload);
	}

	private WebSocketEventType extractEventType(WebSocketEvent<?> event) {
		if (event == null) {
			return null;
		}
		return event.eventType();
	}

	private String extractEventId(WebSocketEvent<?> event) {
		if (event == null) {
			return null;
		}
		return event.eventId();
	}
}
