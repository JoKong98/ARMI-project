package com.armi.project.common.websocket.dto.payload;

import com.armi.project.domain.nursecall.entity.NurseCallPriority;

public record NurseCallCreatedEventPayload(
	Long nurseCallId,
	Long patientId,
	Long bedStationId,
	String roomCode,
	NurseCallPriority priority
) {
}
