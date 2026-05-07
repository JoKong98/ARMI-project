package com.armi.project.controlpc.policy;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

import com.armi.project.common.runtime.model.RobotRuntimeStatus;

class RobotAvailabilityPolicyTest {

	@ParameterizedTest
	@EnumSource(value = RobotRuntimeStatus.class, names = {"IDLE"})
	@DisplayName("DELIVER_OBJECT is allowed only in IDLE")
	void isRobotAvailableForDelivery_allowsOnlyIdle(RobotRuntimeStatus status) {
		assertThat(RobotAvailabilityPolicy.isRobotAvailableForDelivery(status)).isTrue();
	}

	@ParameterizedTest
	@EnumSource(value = RobotRuntimeStatus.class, names = {
		"EXECUTING",
		"RETURNING_HOME",
		"STOPPED",
		"ERROR",
		"OFFLINE",
		"UNKNOWN"
	})
	@DisplayName("DELIVER_OBJECT blocks non-idle runtime states")
	void isRobotAvailableForDelivery_blocksNonIdleStates(RobotRuntimeStatus status) {
		assertThat(RobotAvailabilityPolicy.isRobotAvailableForDelivery(status)).isFalse();
	}

	@ParameterizedTest
	@EnumSource(value = RobotRuntimeStatus.class, names = {"IDLE", "STOPPED", "ERROR", "UNKNOWN"})
	@DisplayName("RETURN_HOME is allowed in recovery-capable states")
	void canExecuteReturnHome_allowsRecoveryCapableStates(RobotRuntimeStatus status) {
		assertThat(RobotAvailabilityPolicy.canExecuteReturnHome(status)).isTrue();
	}

	@ParameterizedTest
	@EnumSource(value = RobotRuntimeStatus.class, names = {"EXECUTING", "RETURNING_HOME", "OFFLINE"})
	@DisplayName("RETURN_HOME blocks executing, duplicate, and offline states")
	void canExecuteReturnHome_blocksUnavailableStates(RobotRuntimeStatus status) {
		assertThat(RobotAvailabilityPolicy.canExecuteReturnHome(status)).isFalse();
	}
}
