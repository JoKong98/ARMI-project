package com.armi.project.domain.nursecall.dto.response;

import java.time.OffsetDateTime;

import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.patient.entity.Sex;

public record NurseCallListItemContext(
	Long nurseCallId,
	Long missionId,
	Long patientId,
	String patientName,
	Integer patientAge,
	Sex patientSex,
	Long bedStationId,
	String roomCode,
	String bedNumber,
	NurseCallPriority priority,
	NurseCallStatus nurseCallStatus,
	String requestText,
	OffsetDateTime createdAt,
	OffsetDateTime resolvedAt
) {
}
