package com.armi.project.common.websocket.dto.payload;

import java.time.OffsetDateTime;

import com.armi.project.domain.nursecall.entity.NurseCallStatus;

public record NurseCallStatusChangedEventPayload(
	Long nurseCallId,
	NurseCallStatus nurseCallStatus,
	Long resolvedBy,
	OffsetDateTime resolvedAt
) {
}
