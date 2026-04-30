package com.armi.project.common.runtime.model;

import java.time.OffsetDateTime;

public record UpdateTabletRuntimeStateCommand(
    String tabletId,
    Long patientId,
    Long bedStationId,
    String robotId,
    Long sessionId,
    Long missionId,
    Long nurseCallId,
    boolean hasActiveSession,
    boolean hasActiveMission,
    boolean hasActiveNurseCall,
    OffsetDateTime updatedAt
) {
}
