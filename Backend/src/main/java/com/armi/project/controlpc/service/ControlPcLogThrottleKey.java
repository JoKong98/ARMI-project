package com.armi.project.controlpc.service;

record ControlPcLogThrottleKey(
	LogScope scope,
	String robotId,
	String controlRequestId,
	Long missionId,
	String taskStatus
) {
}
