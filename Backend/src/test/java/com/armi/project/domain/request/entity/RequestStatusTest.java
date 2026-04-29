package com.armi.project.domain.request.entity;

import java.util.stream.Stream;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.assertj.core.api.Assertions.assertThat;

class RequestStatusTest {

    @ParameterizedTest(name = "{0} -> {1}")
    @MethodSource("allowedTransitions")
    @DisplayName("Request status allows defined transitions")
    void allowedTransitions_canTransition(RequestStatus current, RequestStatus next) {
        assertThat(current.canTransitionTo(next)).isTrue();
    }

    @ParameterizedTest(name = "{0} is terminal")
    @MethodSource("terminalStatuses")
    @DisplayName("Request terminal status is detected")
    void terminalStatus_isTerminal(RequestStatus status) {
        assertThat(status.isTerminal()).isTrue();
    }

    @Test
    @DisplayName("Request status does not allow skipped transitions")
    void skippedTransition_notAllowed() {
        assertThat(RequestStatus.RECEIVED.canTransitionTo(RequestStatus.COMPLETED)).isFalse();
    }

    @Test
    @DisplayName("Request status does not allow backward transitions")
    void backwardTransition_notAllowed() {
        assertThat(RequestStatus.AI_PROCESSING.canTransitionTo(RequestStatus.RECEIVED)).isFalse();
    }

    @Test
    @DisplayName("Request status does not allow same-state transitions")
    void sameState_notAllowed() {
        for (RequestStatus status : RequestStatus.values()) {
            assertThat(status.canTransitionTo(status))
                .as("%s should not transition to itself", status)
                .isFalse();
        }
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("terminalStatuses")
    @DisplayName("Request terminal status does not allow any transition")
    void terminalStatus_noTransitionAllowed(RequestStatus terminal) {
        for (RequestStatus next : RequestStatus.values()) {
            assertThat(terminal.canTransitionTo(next))
                .as("%s should not transition to %s", terminal, next)
                .isFalse();
        }
    }

    private static Stream<Arguments> allowedTransitions() {
        return Stream.of(
            Arguments.of(RequestStatus.RECEIVED, RequestStatus.AI_PROCESSING),
            Arguments.of(RequestStatus.RECEIVED, RequestStatus.FAILED),
            Arguments.of(RequestStatus.RECEIVED, RequestStatus.POLICY_BLOCKED),
            Arguments.of(RequestStatus.AI_PROCESSING, RequestStatus.PARSED),
            Arguments.of(RequestStatus.AI_PROCESSING, RequestStatus.FAILED),
            Arguments.of(RequestStatus.AI_PROCESSING, RequestStatus.FALLBACK),
            Arguments.of(RequestStatus.AI_PROCESSING, RequestStatus.POLICY_BLOCKED),
            Arguments.of(RequestStatus.PARSED, RequestStatus.ACTION_PLANNED),
            Arguments.of(RequestStatus.PARSED, RequestStatus.FAILED),
            Arguments.of(RequestStatus.PARSED, RequestStatus.FALLBACK),
            Arguments.of(RequestStatus.PARSED, RequestStatus.POLICY_BLOCKED),
            Arguments.of(RequestStatus.ACTION_PLANNED, RequestStatus.COMPLETED),
            Arguments.of(RequestStatus.ACTION_PLANNED, RequestStatus.FAILED),
            Arguments.of(RequestStatus.ACTION_PLANNED, RequestStatus.POLICY_BLOCKED)
        );
    }

    private static Stream<RequestStatus> terminalStatuses() {
        return Stream.of(
            RequestStatus.COMPLETED,
            RequestStatus.FAILED,
            RequestStatus.FALLBACK,
            RequestStatus.POLICY_BLOCKED
        );
    }
}
