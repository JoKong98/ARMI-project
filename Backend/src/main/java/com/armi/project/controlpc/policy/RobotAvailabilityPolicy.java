package com.armi.project.controlpc.policy;

import java.util.Set;

import com.armi.project.common.runtime.model.RobotRuntimeStatus;

public final class RobotAvailabilityPolicy {

	private static final Set<RobotRuntimeStatus> DELIVERY_AVAILABLE_STATUSES = Set.of(
		RobotRuntimeStatus.IDLE,
		RobotRuntimeStatus.HOME_READY
	);

	private static final Set<RobotRuntimeStatus> RETURN_HOME_BLOCKED_STATUSES = Set.of(
		RobotRuntimeStatus.RETURNING_HOME,
		RobotRuntimeStatus.EXECUTING,
		RobotRuntimeStatus.DELIVERING,
		RobotRuntimeStatus.BUSY, // BUSY는 기존 호환 상태로, 작업 중인 것으로 간주하여 차단
		RobotRuntimeStatus.OFFLINE
	);

	private RobotAvailabilityPolicy() {
	}

	public static boolean isRobotAvailableForDelivery(RobotRuntimeStatus robotStatus) {
		return DELIVERY_AVAILABLE_STATUSES.contains(robotStatus);
	}

	public static boolean canExecuteReturnHome(RobotRuntimeStatus robotStatus) {
		return !RETURN_HOME_BLOCKED_STATUSES.contains(robotStatus);
	}

	public static boolean isReturnHomeAlreadyInProgress(RobotRuntimeStatus robotStatus) {
		return robotStatus == RobotRuntimeStatus.RETURNING_HOME;
	}

	public static boolean isRobotBusyForReturnHome(RobotRuntimeStatus robotStatus) {
		return robotStatus == RobotRuntimeStatus.BUSY
			|| robotStatus == RobotRuntimeStatus.EXECUTING
			|| robotStatus == RobotRuntimeStatus.DELIVERING;
	}
}
