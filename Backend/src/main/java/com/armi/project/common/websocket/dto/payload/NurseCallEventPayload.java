package com.armi.project.common.websocket.dto.payload;

import com.armi.project.domain.nursecall.entity.NurseCallStatus;

public record NurseCallEventPayload(
	Long nurseCallId,
	String tabletId,
	Long patientId,
	NurseCallStatus nurseCallStatus,
	String message
) {
}
