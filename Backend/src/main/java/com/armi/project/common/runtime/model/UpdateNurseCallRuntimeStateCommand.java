package com.armi.project.common.runtime.model;

import java.time.OffsetDateTime;

import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;

public record UpdateNurseCallRuntimeStateCommand(
    Long nurseCallId,
    Long missionId,
    Long patientId,
    Long bedStationId,
    NurseCallPriority priority,
    NurseCallStatus nurseCallStatus,
    Long resolvedBy,
    OffsetDateTime createdAt,
    OffsetDateTime resolvedAt,
    OffsetDateTime updatedAt
) {
}
