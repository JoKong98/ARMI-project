package com.armi.project.controlpc.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.OffsetDateTime;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

import com.armi.project.controlpc.dto.ControlPcTaskEvent;

@ExtendWith(OutputCaptureExtension.class)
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
	@DisplayName("RETURN_HOME duplicate progress event is skipped")
	void returnHomeDuplicateProgress_isSkipped() {
		ControlPcTaskEvent event = returnHomeProgressEvent("EXECUTING", "return_home", 40, null, 0);
		gate.markPublished(MISSION_ID, event, NOW);

		MissionPublishDecision decision = gate.decide(event, MISSION_ID, NOW.plusSeconds(2));

		assertThat(decision.publish()).isFalse();
		assertThat(decision.reason()).isEqualTo(PublishDecisionReason.DUPLICATE_SKIPPED);
	}

	@Test
	@DisplayName("terminal event publishes once per missionId")
	void decide_terminalPublishesOncePerMissionId() {
		ControlPcTaskEvent event = progressEvent("COMPLETED", "completed", 100, null, 0);
		MissionPublishDecision firstDecision = gate.decide(event, MISSION_ID, NOW);

		assertThat(firstDecision.publish()).isTrue();
		assertThat(firstDecision.reason()).isEqualTo(PublishDecisionReason.TERMINAL_BYPASS);
		gate.markPublished(MISSION_ID, event, NOW);

		MissionPublishDecision duplicateDecision = gate.decide(event, MISSION_ID, NOW.plusNanos(100_000_000));

		assertThat(duplicateDecision.publish()).isFalse();
		assertThat(duplicateDecision.reason()).isEqualTo(PublishDecisionReason.TERMINAL_DUPLICATE_SKIPPED);
		assertThat(duplicateDecision.terminal()).isTrue();
	}

	@Test
	@DisplayName("terminal duplicate logs first duplicate once and throttles same signature")
	void decide_terminalDuplicateLogsFirstSameSignatureOnlyOnce(CapturedOutput output) {
		gate.markPublished(MISSION_ID, progressEvent("COMPLETED", "completed", 100, null, 0), NOW);

		gate.decide(progressEvent("COMPLETED", "completed", 100, null, 0), MISSION_ID, NOW.plusNanos(100_000_000));
		gate.decide(progressEvent("COMPLETED", "completed", 100, null, 0), MISSION_ID, NOW.plusNanos(200_000_000));

		assertThat(output.getOut()).containsOnlyOnce("TERMINAL_DUPLICATE_SKIPPED");
	}

	@Test
	@DisplayName("terminal duplicate with different signature logs warning and skips publish")
	void decide_terminalDuplicateDifferentSignatureLogsWarning(CapturedOutput output) {
		gate.markPublished(MISSION_ID, progressEvent("COMPLETED", "completed", 100, null, 0), NOW);

		MissionPublishDecision decision = gate.decide(
			progressEvent("FAILED", "failed", 100, "HW_ERROR", 0),
			MISSION_ID,
			NOW.plusNanos(100_000_000)
		);

		assertThat(decision.publish()).isFalse();
		assertThat(decision.reason()).isEqualTo(PublishDecisionReason.TERMINAL_DUPLICATE_SKIPPED);
		assertThat(output.getOut()).contains("TERMINAL_DUPLICATE_SIGNATURE_CHANGED");
	}

	@Test
	@DisplayName("safety stop publishes once per missionId")
	void decide_safetyPublishesOncePerMissionId() {
		ControlPcTaskEvent event = progressEvent("SAFETY_STOP", "safety", 100, "ESTOP", 0);
		MissionPublishDecision firstDecision = gate.decide(event, MISSION_ID, NOW);

		assertThat(firstDecision.publish()).isTrue();
		assertThat(firstDecision.reason()).isEqualTo(PublishDecisionReason.SAFETY_BYPASS);
		gate.markPublished(MISSION_ID, event, NOW);

		MissionPublishDecision duplicateDecision = gate.decide(event, MISSION_ID, NOW.plusNanos(100_000_000));

		assertThat(duplicateDecision.publish()).isFalse();
		assertThat(duplicateDecision.reason()).isEqualTo(PublishDecisionReason.TERMINAL_DUPLICATE_SKIPPED);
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

	private ControlPcTaskEvent returnHomeProgressEvent(
		String taskStatus,
		String currentStep,
		Integer progressPercent,
		String errorCode,
		Integer retryCount
	) {
		return new ControlPcTaskEvent(
			MISSION_ID,
			"ROBOT-01",
			"RETURN_HOME",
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
			"ctrl-home",
			null,
			null,
			"execute",
			null,
			null
		);
	}
}
