package com.armi.project.domain.nursecall.dto.projection;

import java.time.OffsetDateTime;

import com.armi.project.domain.nursecall.entity.NurseCallPriority;

public record NurseCallFcmPayloadProjection(
	Long nurseCallId,
	Long missionId,
	Long requestId,
	Long patientId,
	String patientName,
	String roomCode,
	String bedNumber,
	NurseCallPriority priority,
	OffsetDateTime createdAt,
	String requestText
) {
}
