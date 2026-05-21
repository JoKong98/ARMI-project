package com.armi.project.controlpc.dto;

public record RobotControlDispatchResult(
	boolean success,
	Long missionId,
	String taskStatus,
	String controlRequestId,
	String errorCode,
	String message
) {

	public RobotControlDispatchResult(
		boolean success,
		Long missionId,
		String taskStatus,
		String errorCode,
		String message
	) {
		this(success, missionId, taskStatus, null, errorCode, message);
	}

	public static RobotControlDispatchResult success(Long missionId, ControlSubmitResult result) {
		return new RobotControlDispatchResult(
			true,
			missionId,
			result.taskStatus(),
			result.controlRequestId(),
			null,
			result.message()
		);
	}

	public static RobotControlDispatchResult failure(Long missionId, String errorCode, String message) {
		return new RobotControlDispatchResult(false, missionId, null, null, errorCode, message);
	}
}
