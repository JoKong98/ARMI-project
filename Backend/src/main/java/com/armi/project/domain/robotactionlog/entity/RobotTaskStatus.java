package com.armi.project.domain.robotactionlog.entity;

public enum RobotTaskStatus {
	READY,
	RECEIVED,
	VALIDATED,
	MOVING_TO_VIEW,
	DETECTING,
	PENDING,
	TARGET_SELECTED,
	PLANNING,
	EXECUTING,
	PICKED,
	DELIVERING,
	COMPLETED,
	FAILED,
	CANCELED,
	HW_ERROR,
	SAFETY_STOP,
	WAITING_CONFIRMATION,
	UNKNOWN;

	public static RobotTaskStatus from(String value) {
		if (value == null || value.isBlank()) {
			return UNKNOWN;
		}
		try {
			return RobotTaskStatus.valueOf(value.trim().toUpperCase());
		} catch (IllegalArgumentException e) {
			return UNKNOWN;
		}
	}
}
