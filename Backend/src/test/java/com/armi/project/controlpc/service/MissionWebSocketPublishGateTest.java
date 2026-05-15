package com.armi.project.controlpc.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.OffsetDateTime;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.controlpc.dto.ControlPcTaskEvent;

class MissionWebSocketPublishGateTest {

	private static final Long MISSION_ID = 5001L;
	private static final OffsetDateTime NOW = OffsetDateTime.parse("2026-05-15T09:00:00+09:00");

	private final MissionWebSocketPublishGate gate = new MissionWebSocketPublishGate();

	@Test
	@DisplayName("first event publishes with FIRST_EVENT reason")
	void decide_firstEventPublishes() {
		MissionPublishDecision decision = gate.decide(progressEvent("EXECUTING", "grasp", 10, null, 0), MISSION_ID, NOW);

		assertThat(decision.publish()).isTrue();
		assertThat(decision.reason()).isEqualTo(PublishDecisionReason.FIRST_EVENT);
	}

	@Test
	@DisplayName("important status change publishes immediately")
	void decide_importantStatusChangePublishes() {
		gate.markPublished(MISSION_ID, progressEvent("EXECUTING", "grasp", 10, null, 0), NOW);

		MissionPublishDecision decision = gate.decide(
			progressEvent("PICKED", "grasp", 10, null, 0),
			MISSION_ID,
			NOW.plusNanos(100_000_000)
		);

		assertThat(decision.publish()).isTrue();
		assertThat(decision.reason()).isEqualTo(PublishDecisionReason.IMPORTANT_STATUS_CHANGED);
	}

	@Test
	@DisplayName("progress change publishes after throttle interval")
	void decide_progressChangePublishesAfterThrottle() {
		gate.markPublished(MISSION_ID, progressEvent("EXECUTING", "grasp", 10, null, 0), NOW);

		MissionPublishDecision decision = gate.decide(
			progressEvent("EXECUTING", "grasp", 11, null, 0),
			MISSION_ID,
			NOW.plusSeconds(1)
		);

		assertThat(decision.publish()).isTrue();
		assertThat(decision.reason()).isEqualTo(PublishDecisionReason.PROGRESS_THROTTLE_ELAPSED);
	}

	@Test
	@DisplayName("progress change is throttled before interval")
	void decide_progressChangeThrottledBeforeInterval() {
		gate.markPublished(MISSION_ID, progressEvent("EXECUTING", "grasp", 10, null, 0), NOW);

		MissionPublishDecision decision = gate.decide(
			progressEvent("EXECUTING", "grasp", 11, null, 0),
			MISSION_ID,
			NOW.plusNanos(500_000_000)
		);

		assertThat(decision.publish()).isFalse();
		assertThat(decision.reason()).isEqualTo(PublishDecisionReason.THROTTLED);
	}

	@Test
	@DisplayName("duplicate event is skipped")
	void decide_duplicateSkipped() {
		ControlPcTaskEvent event = progressEvent("EXECUTING", "grasp", 10, null, 0);
		gate.markPublished(MISSION_ID, event, NOW);

		MissionPublishDecision decision = gate.decide(event, MISSION_ID, NOW.plusSeconds(2));

		assertThat(decision.publish()).isFalse();
		assertThat(decision.reason()).isEqualTo(PublishDecisionReason.DUPLICATE_SKIPPED);
	}

	@Test
	@DisplayName("terminal event bypasses dedup and throttle")
	void decide_terminalBypassesDedup() {
		gate.markPublished(MISSION_ID, progressEvent("COMPLETED", "completed", 100, null, 0), NOW);

		MissionPublishDecision decision = gate.decide(
			progressEvent("COMPLETED", "completed", 100, null, 0),
			MISSION_ID,
			NOW.plusNanos(100_000_000)
		);

		assertThat(decision.publish()).isTrue();
		assertThat(decision.reason()).isEqualTo(PublishDecisionReason.TERMINAL_BYPASS);
		assertThat(decision.terminal()).isTrue();
		assertThat(decision.bypassThrottle()).isTrue();
	}

	@Test
	@DisplayName("safety stop bypasses dedup and throttle")
	void decide_safetyBypassesDedup() {
		gate.markPublished(MISSION_ID, progressEvent("SAFETY_STOP", "safety", 100, "ESTOP", 0), NOW);

		MissionPublishDecision decision = gate.decide(
			progressEvent("SAFETY_STOP", "safety", 100, "ESTOP", 0),
			MISSION_ID,
			NOW.plusNanos(100_000_000)
		);

		assertThat(decision.publish()).isTrue();
		assertThat(decision.reason()).isEqualTo(PublishDecisionReason.SAFETY_BYPASS);
		assertThat(decision.terminal()).isTrue();
		assertThat(decision.bypassThrottle()).isTrue();
	}

	@Test
	@DisplayName("markPublished updates publish snapshot state")
	void markPublished_updatesSnapshotState() {
		assertThat(gate.hasPublishedState(MISSION_ID)).isFalse();

		gate.markPublished(MISSION_ID, progressEvent("EXECUTING", "grasp", 10, null, 0), NOW);

		assertThat(gate.hasPublishedState(MISSION_ID)).isTrue();
	}

	private ControlPcTaskEvent progressEvent(
		String taskStatus,
		String currentStep,
		Integer progressPercent,
		String errorCode,
		Integer retryCount
	) {
		return new ControlPcTaskEvent(
			MISSION_ID,
			"ROBOT-01",
			"PICK_AND_DELIVER",
			taskStatus,
			currentStep,
			progressPercent,
			"message",
			errorCode,
			null,
			"SUCCESS",
			retryCount,
			null,
			null,
			null,
			null,
			null,
			"ctrl-1",
			null,
			null,
			null,
			null,
			null
		);
	}
}
