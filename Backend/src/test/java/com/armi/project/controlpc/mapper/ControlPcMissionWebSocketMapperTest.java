package com.armi.project.controlpc.mapper;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.common.websocket.dto.payload.MissionCompletedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionFailedEventPayload;
import com.armi.project.common.websocket.dto.payload.MissionProgressEventPayload;
import com.armi.project.common.websocket.dto.payload.SafetyStopEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;

class ControlPcMissionWebSocketMapperTest {

	private final ControlPcMissionWebSocketMapper mapper = new ControlPcMissionWebSocketMapper();

	@Test
	@DisplayName("Progress Control PC event maps to mission progress payload")
	void toMissionWebSocketEvent_progress() {
		ControlPcTaskEvent event = taskEvent("EXECUTING");

		MappedMissionWebSocketEvent mappedEvent = mapper.toMissionWebSocketEvent(event);

		assertThat(mappedEvent.eventType()).isEqualTo(WebSocketEventType.MISSION_PROGRESS);
		assertThat(mappedEvent.payload()).isInstanceOf(MissionProgressEventPayload.class);
		MissionProgressEventPayload payload = (MissionProgressEventPayload)mappedEvent.payload();
		assertThat(payload.missionId()).isEqualTo(1L);
		assertThat(payload.taskStatus()).isEqualTo("EXECUTING");
		assertThat(payload.currentStep()).isEqualTo("grasp");
		assertThat(payload.progressPercent()).isEqualTo(45);
		assertThat(payload.message()).isEqualTo("message");
		assertThat(payload.retryCount()).isEqualTo(2);
		assertThat(payload.missionStatus().name()).isEqualTo("IN_PROGRESS");
		assertThat(payload.controlRequestId()).isEqualTo("ctrl-1");
		assertThat(payload.robotId()).isEqualTo("ROBOT-01");
	}

	@Test
	@DisplayName("COMPLETED Control PC event maps to mission completed payload")
	void toMissionWebSocketEvent_completed() {
		ControlPcTaskEvent event = taskEvent("COMPLETED");

		MappedMissionWebSocketEvent mappedEvent = mapper.toMissionWebSocketEvent(event);

		assertThat(mappedEvent.eventType()).isEqualTo(WebSocketEventType.MISSION_COMPLETED);
		assertThat(mappedEvent.payload()).isInstanceOf(MissionCompletedEventPayload.class);
		MissionCompletedEventPayload payload = (MissionCompletedEventPayload)mappedEvent.payload();
		assertThat(payload.missionId()).isEqualTo(1L);
		assertThat(payload.taskStatus()).isEqualTo("COMPLETED");
		assertThat(payload.result()).isEqualTo("SUCCESS");
		assertThat(payload.message()).isEqualTo("message");
		assertThat(payload.progressPercent()).isEqualTo(45);
		assertThat(payload.missionStatus().name()).isEqualTo("COMPLETED");
	}

	@Test
	@DisplayName("FAILED Control PC event maps to mission failed payload")
	void toMissionWebSocketEvent_failed() {
		ControlPcTaskEvent event = taskEvent("FAILED");

		MappedMissionWebSocketEvent mappedEvent = mapper.toMissionWebSocketEvent(event);

		assertThat(mappedEvent.eventType()).isEqualTo(WebSocketEventType.MISSION_FAILED);
		assertThat(mappedEvent.payload()).isInstanceOf(MissionFailedEventPayload.class);
		MissionFailedEventPayload payload = (MissionFailedEventPayload)mappedEvent.payload();
		assertThat(payload.missionId()).isEqualTo(1L);
		assertThat(payload.taskStatus()).isEqualTo("FAILED");
		assertThat(payload.errorCode()).isEqualTo("CONTROL_TIMEOUT");
		assertThat(payload.failReason()).isEqualTo("timeout");
		assertThat(payload.message()).isEqualTo("message");
		assertThat(payload.retryCount()).isEqualTo(2);
		assertThat(payload.progressPercent()).isEqualTo(45);
		assertThat(payload.missionStatus().name()).isEqualTo("FAILED");
	}

	@Test
	@DisplayName("HW_ERROR Control PC event maps to mission failed payload")
	void toMissionWebSocketEvent_hardwareError() {
		ControlPcTaskEvent event = taskEvent("HW_ERROR");

		MappedMissionWebSocketEvent mappedEvent = mapper.toMissionWebSocketEvent(event);

		assertThat(mappedEvent.eventType()).isEqualTo(WebSocketEventType.MISSION_FAILED);
		assertThat(mappedEvent.payload()).isInstanceOf(MissionFailedEventPayload.class);
	}

	@Test
	@DisplayName("SAFETY_STOP Control PC event maps to safety stop payload")
	void toMissionWebSocketEvent_safetyStop() {
		ControlPcTaskEvent event = taskEvent("SAFETY_STOP");

		MappedMissionWebSocketEvent mappedEvent = mapper.toMissionWebSocketEvent(event);

		assertThat(mappedEvent.eventType()).isEqualTo(WebSocketEventType.SAFETY_STOP);
		assertThat(mappedEvent.eventType()).isNotEqualTo(WebSocketEventType.MISSION_FAILED);
		assertThat(mappedEvent.payload()).isInstanceOf(SafetyStopEventPayload.class);
		SafetyStopEventPayload payload = (SafetyStopEventPayload)mappedEvent.payload();
		assertThat(payload.missionId()).isEqualTo(1L);
		assertThat(payload.robotId()).isEqualTo("ROBOT-01");
		assertThat(payload.taskStatus()).isEqualTo("SAFETY_STOP");
		assertThat(payload.message()).isEqualTo("message");
		assertThat(payload.errorCode()).isEqualTo("CONTROL_TIMEOUT");
		assertThat(payload.progressPercent()).isEqualTo(45);
		assertThat(payload.missionStatus().name()).isEqualTo("CANCELED");
	}

	@Test
	@DisplayName("CANCELED Control PC event stays mission progress in mapper because processor owns canceled payload")
	void toMissionWebSocketEvent_canceledFallsBackToProgress() {
		ControlPcTaskEvent event = taskEvent("CANCELED");

		MappedMissionWebSocketEvent mappedEvent = mapper.toMissionWebSocketEvent(event);

		assertThat(mappedEvent.eventType()).isEqualTo(WebSocketEventType.MISSION_PROGRESS);
		assertThat(mappedEvent.eventType()).isNotEqualTo(WebSocketEventType.SAFETY_STOP);
		assertThat(mappedEvent.payload()).isInstanceOf(MissionProgressEventPayload.class);
	}

	private ControlPcTaskEvent taskEvent(String taskStatus) {
		return new ControlPcTaskEvent(
			1L,
			"ROBOT-01",
			"PICK_AND_DELIVER",
			taskStatus,
			"grasp",
			45,
			"message",
			"CONTROL_TIMEOUT",
			"timeout",
			"SUCCESS",
			2,
			1760000000000L,
			null,
			null,
			null,
			null,
			"ctrl-1",
			null,
			null,
			null,
			null,
			null
		);
	}
}
