package com.armi.project.common.runtime.model;

import java.time.OffsetDateTime;
import java.util.List;

import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;

public record UpdateMissionRuntimeStateCommand(
    Long missionId,
    Long requestId,
    Long sessionId,
    Long patientId,
    String tabletId,
    Long bedStationId,
    String robotId,
    Intent intent,
    MissionStatus missionStatus,
    String requestedTarget,
    String currentStep,
    Integer progressPercent,
    Integer etaSeconds,
    List<?> stepList,
    RobotTaskStatus taskStatus,
    String message,
    String errorCode,
    Integer retryCount,
    String failReason,
    OffsetDateTime updatedAt
) {
}
