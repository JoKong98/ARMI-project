package com.armi.project.controlpc.policy;

import java.util.Set;

import com.armi.project.common.runtime.model.RobotRuntimeStatus;

public final class RobotAvailabilityPolicy {

	private static final Set<RobotRuntimeStatus> RETURN_HOME_ALLOWED_STATUSES = Set.of(
		RobotRuntimeStatus.IDLE,
		RobotRuntimeStatus.STOPPED,
		RobotRuntimeStatus.ERROR,
		RobotRuntimeStatus.UNKNOWN
	);

	private static final Set<RobotRuntimeStatus> RETURN_HOME_BUSY_STATUSES = Set.of(RobotRuntimeStatus.EXECUTING);

	private RobotAvailabilityPolicy() {
	}

	public static boolean isRobotAvailableForDelivery(RobotRuntimeStatus robotStatus) {
		return robotStatus == RobotRuntimeStatus.IDLE;
	}

	public static boolean canExecuteReturnHome(RobotRuntimeStatus robotStatus) {
		return RETURN_HOME_ALLOWED_STATUSES.contains(robotStatus);
	}

	public static boolean isReturnHomeAlreadyInProgress(RobotRuntimeStatus robotStatus) {
		return robotStatus == RobotRuntimeStatus.RETURNING_HOME;
	}

	public static boolean isRobotBusyForReturnHome(RobotRuntimeStatus robotStatus) {
		return RETURN_HOME_BUSY_STATUSES.contains(robotStatus);
	}
}
