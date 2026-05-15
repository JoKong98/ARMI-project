package com.armi.project.controlpc.service;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.controlpc.dto.ControlPcTaskEvent;

class ControlPcEventLogGateTest {

	private final ControlPcEventLogGate gate = new ControlPcEventLogGate();

	@Test
	@DisplayName("missing mission warn is throttled by equivalent event key")
	void decideMissingMissionContext_throttlesEquivalentWarn() {
		ControlPcTaskEvent event = taskEvent(null, "ROBOT-01", "EXECUTING", "ctrl-1");

		ControlPcLogDecision first = gate.decideMissingMissionContext(event, 1_000L);
		ControlPcLogDecision second = gate.decideMissingMissionContext(event, 2_000L);

		assertThat(first.log()).isTrue();
		assertThat(first.level()).isEqualTo(LogDecisionLevel.WARN);
		assertThat(second.log()).isFalse();
		assertThat(second.throttled()).isTrue();
	}

	@Test
	@DisplayName("missing mission warn is emitted again after throttle window")
	void decideMissingMissionContext_allowsWarnAfterThrottleWindow() {
		ControlPcTaskEvent event = taskEvent(null, "ROBOT-01", "EXECUTING", "ctrl-1");

		gate.decideMissingMissionContext(event, 1_000L);
		ControlPcLogDecision next = gate.decideMissingMissionContext(event, 4_000L);

		assertThat(next.log()).isTrue();
		assertThat(next.level()).isEqualTo(LogDecisionLevel.WARN);
	}

	@Test
	@DisplayName("resolution info and missing mission warn use different throttle keys")
	void decisions_useDifferentKeysByLogScope() {
		ControlPcTaskEvent event = taskEvent(null, "ROBOT-01", "EXECUTING", "ctrl-1");

		ControlPcLogDecision info = gate.decideMissionResolution(
			taskEvent(5001L, "ROBOT-01", "COMPLETED", "ctrl-1"),
			5001L,
			1_000L
		);
		ControlPcLogDecision missing = gate.decideMissingMissionContext(event, 1_000L);

		assertThat(info.log()).isTrue();
		assertThat(info.key().scope()).isEqualTo(LogScope.MISSION_RESOLUTION_INFO);
		assertThat(missing.log()).isTrue();
		assertThat(missing.key().scope()).isEqualTo(LogScope.MISSING_MISSION_CONTEXT);
		assertThat(info.key()).isNotEqualTo(missing.key());
	}

	@Test
	@DisplayName("robotId 없는 event는 controlRequestId와 taskStatus fallback key로 throttle된다")
	void decideMissingMissionContext_usesFallbackKeyWithoutRobotId() {
		ControlPcTaskEvent firstEvent = taskEvent(null, null, "FAILED", "ctrl-1");
		ControlPcTaskEvent sameFallbackKey = taskEvent(null, null, "FAILED", "ctrl-1");
		ControlPcTaskEvent differentControlRequestId = taskEvent(null, null, "FAILED", "ctrl-2");

		ControlPcLogDecision first = gate.decideMissingMissionContext(firstEvent, 1_000L);
		ControlPcLogDecision second = gate.decideMissingMissionContext(sameFallbackKey, 2_000L);
		ControlPcLogDecision third = gate.decideMissingMissionContext(differentControlRequestId, 2_000L);

		assertThat(first.log()).isTrue();
		assertThat(first.key().robotId()).isNull();
		assertThat(first.key().controlRequestId()).isEqualTo("ctrl-1");
		assertThat(second.log()).isFalse();
		assertThat(third.log()).isTrue();
	}

	@Test
	@DisplayName("resolution failure warn is throttled independently")
	void decideMissionResolution_throttlesFailureWarn() {
		ControlPcTaskEvent event = taskEvent(null, "ROBOT-01", "FAILED", "ctrl-1");

		ControlPcLogDecision first = gate.decideMissionResolution(event, null, 1_000L);
		ControlPcLogDecision second = gate.decideMissionResolution(event, null, 2_000L);

		assertThat(first.log()).isTrue();
		assertThat(first.scope()).isEqualTo(LogScope.MISSION_RESOLUTION_FAILED);
		assertThat(second.log()).isFalse();
		assertThat(second.throttled()).isTrue();
	}

	private ControlPcTaskEvent taskEvent(Long missionId, String robotId, String taskStatus, String controlRequestId) {
		return new ControlPcTaskEvent(
			missionId,
			robotId,
			"PICK_AND_DELIVER",
			taskStatus,
			"grasp",
			50,
			"message",
			null,
			null,
			"SUCCESS",
			0,
			null,
			null,
			null,
			null,
			null,
			controlRequestId,
			null,
			null,
			null,
			null,
			null
		);
	}
}
