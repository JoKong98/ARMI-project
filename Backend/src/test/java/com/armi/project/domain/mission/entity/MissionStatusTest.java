package com.armi.project.domain.mission.entity;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class MissionStatusTest {

	@Test
	@DisplayName("RECEIVED에서 AI_PROCESSING으로 전이 가능하다")
	void receivedToAiProcessing_allowed() {
		assertThat(MissionStatus.RECEIVED.canTransitionTo(MissionStatus.AI_PROCESSING)).isTrue();
	}

	@Test
	@DisplayName("RECEIVED에서 CANCELED로 전이 가능하다")
	void receivedToCanceled_allowed() {
		assertThat(MissionStatus.RECEIVED.canTransitionTo(MissionStatus.CANCELED)).isTrue();
	}

	@Test
	@DisplayName("RECEIVED에서 READY로 전이 가능하다")
	void receivedToReady_allowed() {
		assertThat(MissionStatus.RECEIVED.canTransitionTo(MissionStatus.READY)).isTrue();
	}

	@Test
	@DisplayName("AI_PROCESSING에서 READY로 전이 가능하다")
	void aiProcessingToReady_allowed() {
		assertThat(MissionStatus.AI_PROCESSING.canTransitionTo(MissionStatus.READY)).isTrue();
	}

	@Test
	@DisplayName("AI_PROCESSING에서 FALLBACK으로 전이 가능하다")
	void aiProcessingToFallback_allowed() {
		assertThat(MissionStatus.AI_PROCESSING.canTransitionTo(MissionStatus.FALLBACK)).isTrue();
	}

	@Test
	@DisplayName("AI_PROCESSING에서 FAILED로 전이 가능하다")
	void aiProcessingToFailed_allowed() {
		assertThat(MissionStatus.AI_PROCESSING.canTransitionTo(MissionStatus.FAILED)).isTrue();
	}

	@Test
	@DisplayName("READY에서 IN_PROGRESS로 전이 가능하다")
	void readyToInProgress_allowed() {
		assertThat(MissionStatus.READY.canTransitionTo(MissionStatus.IN_PROGRESS)).isTrue();
	}

	@Test
	@DisplayName("IN_PROGRESS에서 COMPLETED로 전이 가능하다")
	void inProgressToCompleted_allowed() {
		assertThat(MissionStatus.IN_PROGRESS.canTransitionTo(MissionStatus.COMPLETED)).isTrue();
	}

	@Test
	@DisplayName("IN_PROGRESS에서 FALLBACK으로 전이 가능하다")
	void inProgressToFallback_allowed() {
		assertThat(MissionStatus.IN_PROGRESS.canTransitionTo(MissionStatus.FALLBACK)).isTrue();
	}

	@Test
	@DisplayName("RECEIVED에서 IN_PROGRESS로 단계를 건너뛰는 전이는 허용되지 않는다")
	void receivedToInProgress_notAllowed() {
		assertThat(MissionStatus.RECEIVED.canTransitionTo(MissionStatus.IN_PROGRESS)).isFalse();
	}

	@Test
	@DisplayName("READY에서 AI_PROCESSING으로 역행 전이는 허용되지 않는다")
	void readyToAiProcessing_notAllowed() {
		assertThat(MissionStatus.READY.canTransitionTo(MissionStatus.AI_PROCESSING)).isFalse();
	}

	@Test
	@DisplayName("동일 상태로의 전이는 허용되지 않는다")
	void sameState_notAllowed() {
		assertThat(MissionStatus.RECEIVED.canTransitionTo(MissionStatus.RECEIVED)).isFalse();
		assertThat(MissionStatus.IN_PROGRESS.canTransitionTo(MissionStatus.IN_PROGRESS)).isFalse();
	}

	@Test
	@DisplayName("COMPLETED는 종료 상태이다")
	void completed_isTerminal() {
		assertThat(MissionStatus.COMPLETED.isTerminal()).isTrue();
	}

	@Test
	@DisplayName("FAILED는 종료 상태이다")
	void failed_isTerminal() {
		assertThat(MissionStatus.FAILED.isTerminal()).isTrue();
	}

	@Test
	@DisplayName("CANCELED는 종료 상태이다")
	void canceled_isTerminal() {
		assertThat(MissionStatus.CANCELED.isTerminal()).isTrue();
	}

	@Test
	@DisplayName("FALLBACK은 종료 상태이다")
	void fallback_isTerminal() {
		assertThat(MissionStatus.FALLBACK.isTerminal()).isTrue();
	}

	@Test
	@DisplayName("POLICY_BLOCKED는 종료 상태이다")
	void policyBlocked_isTerminal() {
		assertThat(MissionStatus.POLICY_BLOCKED.isTerminal()).isTrue();
	}

	@Test
	@DisplayName("종료 상태에서 모든 전이는 허용되지 않는다")
	void terminalStatus_noTransitionAllowed() {
		for (MissionStatus terminal : new MissionStatus[]{
			MissionStatus.COMPLETED, MissionStatus.FAILED,
			MissionStatus.CANCELED, MissionStatus.FALLBACK, MissionStatus.POLICY_BLOCKED
		}) {
			for (MissionStatus next : MissionStatus.values()) {
				assertThat(terminal.canTransitionTo(next))
					.as("%s → %s 전이는 허용되지 않아야 한다", terminal, next)
					.isFalse();
			}
		}
	}
}
