package com.armi.project.domain.mission.dto.response;

import java.util.List;

public record MissionStateResponse(
	Long missionId,
	Long requestId,
	Long sessionId,
	Long patientId,
	String tabletId,
	Long bedStationId,
	String robotId,
	String taskType,
	String intent,
	String missionStatus,
	String taskStatus,
	String requestedTarget,
	String currentStep,
	Integer progressPercent,
	Integer etaSeconds,
	List<MissionStepResponse> stepList,
	String message,
	String failReason,
	String errorCode,
	Integer retryCount,
	boolean robotAvailable,
	boolean nurseCallEnabled,
	boolean emergencyStopEnabled
) {

	public record MissionStepResponse(
		String code,
		String label,
		boolean done,
		boolean active
	) {
	}
}
