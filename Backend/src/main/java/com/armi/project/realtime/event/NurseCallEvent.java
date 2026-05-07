package com.armi.project.realtime.event;

import java.time.OffsetDateTime;

import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;

public record NurseCallEvent(
	String eventType,
	String tabletId,
	Long nurseCallId,
	Long missionId,
	Long requestId,
	Long sessionId,
	Long patientId,
	NurseCallStatus nurseCallStatus,
	NurseCallPriority priority,
	OffsetDateTime createdAt,
	OffsetDateTime resolvedAt,
	boolean cancelEnabled,
	String message
) {
}
