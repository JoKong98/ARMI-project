package com.armi.project.common.runtime.model;

import java.time.OffsetDateTime;

import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;

public record UpdateRobotRuntimeStateCommand(
	String robotId,
	RobotRuntimeStatus robotStatus,
	Long currentMissionId,
	RobotTaskStatus lastTaskStatus,
	String lastErrorCode,
	OffsetDateTime lastSeenAt
) {
}
