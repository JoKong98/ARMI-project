package com.armi.project.domain.nursecall.dto.response;

import java.time.OffsetDateTime;

import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;

public record NurseCallListItemContext(
	Long nurseCallId,
	Long missionId,
	Long patientId,
	String patientName,
	Long bedStationId,
	String roomCode,
	String bedNumber,
	NurseCallPriority priority,
	NurseCallStatus nurseCallStatus,
	OffsetDateTime createdAt,
	OffsetDateTime resolvedAt
) {
}
