package com.armi.project.domain.mission.entity;

import java.util.stream.Stream;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.assertj.core.api.Assertions.assertThat;

class MissionStatusTest {

    @ParameterizedTest(name = "{0} -> {1}")
    @MethodSource("allowedTransitions")
    @DisplayName("Mission status allows defined transitions")
    void allowedTransitions_canTransition(MissionStatus current, MissionStatus next) {
        assertThat(current.canTransitionTo(next)).isTrue();
    }

    @ParameterizedTest(name = "{0} is terminal")
    @MethodSource("terminalStatuses")
    @DisplayName("Mission terminal status is detected")
    void terminalStatus_isTerminal(MissionStatus status) {
        assertThat(status.isTerminal()).isTrue();
    }

    @Test
    @DisplayName("Mission status does not allow skipped transitions")
    void skippedTransition_notAllowed() {
        assertThat(MissionStatus.RECEIVED.canTransitionTo(MissionStatus.COMPLETED)).isFalse();
    }

    @Test
    @DisplayName("Mission status does not allow backward transitions")
    void backwardTransition_notAllowed() {
        assertThat(MissionStatus.READY.canTransitionTo(MissionStatus.AI_PROCESSING)).isFalse();
    }

    @Test
    @DisplayName("Mission status does not allow same-state transitions")
    void sameState_notAllowed() {
        for (MissionStatus status : MissionStatus.values()) {
            assertThat(status.canTransitionTo(status))
                .as("%s should not transition to itself", status)
                .isFalse();
        }
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("terminalStatuses")
    @DisplayName("Mission terminal status does not allow any transition")
    void terminalStatus_noTransitionAllowed(MissionStatus terminal) {
        for (MissionStatus next : MissionStatus.values()) {
            assertThat(terminal.canTransitionTo(next))
                .as("%s should not transition to %s", terminal, next)
                .isFalse();
        }
    }

    private static Stream<Arguments> allowedTransitions() {
        return Stream.of(
            Arguments.of(MissionStatus.RECEIVED, MissionStatus.AI_PROCESSING),
            Arguments.of(MissionStatus.RECEIVED, MissionStatus.FAILED),
            Arguments.of(MissionStatus.RECEIVED, MissionStatus.CANCELED),
            Arguments.of(MissionStatus.RECEIVED, MissionStatus.POLICY_BLOCKED),
            Arguments.of(MissionStatus.AI_PROCESSING, MissionStatus.READY),
            Arguments.of(MissionStatus.AI_PROCESSING, MissionStatus.FAILED),
            Arguments.of(MissionStatus.AI_PROCESSING, MissionStatus.FALLBACK),
            Arguments.of(MissionStatus.AI_PROCESSING, MissionStatus.POLICY_BLOCKED),
            Arguments.of(MissionStatus.READY, MissionStatus.IN_PROGRESS),
            Arguments.of(MissionStatus.READY, MissionStatus.FAILED),
            Arguments.of(MissionStatus.READY, MissionStatus.CANCELED),
            Arguments.of(MissionStatus.READY, MissionStatus.POLICY_BLOCKED),
            Arguments.of(MissionStatus.IN_PROGRESS, MissionStatus.COMPLETED),
            Arguments.of(MissionStatus.IN_PROGRESS, MissionStatus.FAILED),
            Arguments.of(MissionStatus.IN_PROGRESS, MissionStatus.CANCELED),
            Arguments.of(MissionStatus.IN_PROGRESS, MissionStatus.FALLBACK)
        );
    }

    private static Stream<MissionStatus> terminalStatuses() {
        return Stream.of(
            MissionStatus.COMPLETED,
            MissionStatus.FAILED,
            MissionStatus.CANCELED,
            MissionStatus.FALLBACK,
            MissionStatus.POLICY_BLOCKED
        );
    }
}
