package com.armi.project.domain.request.entity;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class RequestStatusTest {

	@Test
	@DisplayName("RECEIVED에서 AI_PROCESSING으로 전이 가능하다")
	void receivedToAiProcessing_allowed() {
		assertThat(RequestStatus.RECEIVED.canTransitionTo(RequestStatus.AI_PROCESSING)).isTrue();
	}

	@Test
	@DisplayName("RECEIVED에서 FAILED로 전이 가능하다")
	void receivedToFailed_allowed() {
		assertThat(RequestStatus.RECEIVED.canTransitionTo(RequestStatus.FAILED)).isTrue();
	}

	@Test
	@DisplayName("RECEIVED에서 POLICY_BLOCKED로 전이 가능하다")
	void receivedToPolicyBlocked_allowed() {
		assertThat(RequestStatus.RECEIVED.canTransitionTo(RequestStatus.POLICY_BLOCKED)).isTrue();
	}

	@Test
	@DisplayName("AI_PROCESSING에서 PARSED로 전이 가능하다")
	void aiProcessingToParsed_allowed() {
		assertThat(RequestStatus.AI_PROCESSING.canTransitionTo(RequestStatus.PARSED)).isTrue();
	}

	@Test
	@DisplayName("AI_PROCESSING에서 FALLBACK으로 전이 가능하다")
	void aiProcessingToFallback_allowed() {
		assertThat(RequestStatus.AI_PROCESSING.canTransitionTo(RequestStatus.FALLBACK)).isTrue();
	}

	@Test
	@DisplayName("AI_PROCESSING에서 FAILED로 전이 가능하다")
	void aiProcessingToFailed_allowed() {
		assertThat(RequestStatus.AI_PROCESSING.canTransitionTo(RequestStatus.FAILED)).isTrue();
	}

	@Test
	@DisplayName("AI_PROCESSING to COMPLETED is allowed for no-action conversation responses")
	void aiProcessingToCompleted_allowed() {
		assertThat(RequestStatus.AI_PROCESSING.canTransitionTo(RequestStatus.COMPLETED)).isTrue();
	}

	@Test
	@DisplayName("PARSED to ACTION_PLANNED is allowed")
	void parsedToActionPlanned_allowed() {
		assertThat(RequestStatus.PARSED.canTransitionTo(RequestStatus.ACTION_PLANNED)).isTrue();
	}

	@Test
	@DisplayName("ACTION_PLANNED에서 COMPLETED로 전이 가능하다")
	void actionPlannedToCompleted_allowed() {
		assertThat(RequestStatus.ACTION_PLANNED.canTransitionTo(RequestStatus.COMPLETED)).isTrue();
	}

	@Test
	@DisplayName("RECEIVED에서 COMPLETED로 단계를 건너뛰는 전이는 허용되지 않는다")
	void receivedToCompleted_notAllowed() {
		assertThat(RequestStatus.RECEIVED.canTransitionTo(RequestStatus.COMPLETED)).isFalse();
	}

	@Test
	@DisplayName("AI_PROCESSING에서 RECEIVED로 역행 전이는 허용되지 않는다")
	void aiProcessingToReceived_notAllowed() {
		assertThat(RequestStatus.AI_PROCESSING.canTransitionTo(RequestStatus.RECEIVED)).isFalse();
	}

	@Test
	@DisplayName("동일 상태로의 전이는 허용되지 않는다")
	void sameState_notAllowed() {
		assertThat(RequestStatus.RECEIVED.canTransitionTo(RequestStatus.RECEIVED)).isFalse();
		assertThat(RequestStatus.AI_PROCESSING.canTransitionTo(RequestStatus.AI_PROCESSING)).isFalse();
	}

	@Test
	@DisplayName("COMPLETED는 종료 상태이다")
	void completed_isTerminal() {
		assertThat(RequestStatus.COMPLETED.isTerminal()).isTrue();
	}

	@Test
	@DisplayName("FAILED는 종료 상태이다")
	void failed_isTerminal() {
		assertThat(RequestStatus.FAILED.isTerminal()).isTrue();
	}

	@Test
	@DisplayName("FALLBACK은 종료 상태이다")
	void fallback_isTerminal() {
		assertThat(RequestStatus.FALLBACK.isTerminal()).isTrue();
	}

	@Test
	@DisplayName("POLICY_BLOCKED는 종료 상태이다")
	void policyBlocked_isTerminal() {
		assertThat(RequestStatus.POLICY_BLOCKED.isTerminal()).isTrue();
	}

	@Test
	@DisplayName("종료 상태에서 모든 전이는 허용되지 않는다")
	void terminalStatus_noTransitionAllowed() {
		for (RequestStatus terminal : new RequestStatus[]{
			RequestStatus.COMPLETED, RequestStatus.FAILED,
			RequestStatus.FALLBACK, RequestStatus.POLICY_BLOCKED
		}) {
			for (RequestStatus next : RequestStatus.values()) {
				assertThat(terminal.canTransitionTo(next))
					.as("%s → %s 전이는 허용되지 않아야 한다", terminal, next)
					.isFalse();
			}
		}
	}
}
