package com.armi.project.controlpc.service;

import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;

record MissionWebSocketPublishSnapshot(
	Long missionId,
	RobotTaskStatus taskStatus,
	String currentStep,
	Integer progressPercent,
	String errorCode,
	Integer retryCount
) {
}
