package com.armi.project.controlpc.service;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class RobotMissionFailureLogGateTest {

	private final RobotMissionFailureLogGate gate = new RobotMissionFailureLogGate();

	@Test
	@DisplayName("missionless HW_ERROR 로그는 robotId와 errorCode 기준으로 throttle된다")
	void shouldLogMissionlessHwError_throttlesByRobotAndErrorCode() {
		assertThat(gate.shouldLogMissionlessHwError("ROB-001", "DIAGNOSTICS_TIMEOUT", 1_000L)).isTrue();
		assertThat(gate.shouldLogMissionlessHwError("ROB-001", "DIAGNOSTICS_TIMEOUT", 30_000L)).isFalse();
		assertThat(gate.shouldLogMissionlessHwError("ROB-001", "DIAGNOSTICS_TIMEOUT", 61_000L)).isTrue();
		assertThat(gate.shouldLogMissionlessHwError("ROB-002", "DIAGNOSTICS_TIMEOUT", 62_000L)).isTrue();
	}

	@Test
	@DisplayName("active mission 없음 HW_ERROR 로그는 robotId와 errorCode 기준으로 throttle된다")
	void shouldLogNoActiveMissionForHwError_throttlesByRobotAndErrorCode() {
		assertThat(gate.shouldLogNoActiveMissionForHwError("ROB-001", "DIAGNOSTICS_TIMEOUT", 1_000L)).isTrue();
		assertThat(gate.shouldLogNoActiveMissionForHwError("ROB-001", "DIAGNOSTICS_TIMEOUT", 30_000L)).isFalse();
		assertThat(gate.shouldLogNoActiveMissionForHwError("ROB-001", "DIAGNOSTICS_TIMEOUT", 61_000L)).isTrue();
	}

	@Test
	@DisplayName("Redis side-effect 실패 로그는 operation과 key 기준으로 throttle된다")
	void shouldLogSideEffectFailure_throttlesByOperationAndKey() {
		assertThat(gate.shouldLogSideEffectFailure("redis_mission_update", "mission_state:5001", 1_000L)).isTrue();
		assertThat(gate.shouldLogSideEffectFailure("redis_mission_update", "mission_state:5001", 20_000L)).isFalse();
		assertThat(gate.shouldLogSideEffectFailure("redis_mission_update", "mission_state:5001", 31_000L)).isTrue();
		assertThat(gate.shouldLogSideEffectFailure("robot_status_error_update", "robot_status:ROB-001", 32_000L))
			.isTrue();
	}

	@Test
	@DisplayName("WebSocket 실패 로그는 destinationType, eventType, missionId 기준으로 throttle된다")
	void shouldLogWebSocketFailure_throttlesByDestinationEventAndMission() {
		assertThat(gate.shouldLogWebSocketFailure("mission", 5001L, "MISSION_FAILED", 1_000L)).isTrue();
		assertThat(gate.shouldLogWebSocketFailure("mission", 5001L, "MISSION_FAILED", 20_000L)).isFalse();
		assertThat(gate.shouldLogWebSocketFailure("mission", 5001L, "MISSION_FAILED", 31_000L)).isTrue();
		assertThat(gate.shouldLogWebSocketFailure("tablet", 5001L, "MISSION_FAILED", 32_000L)).isTrue();
	}

	@Test
	@DisplayName("DB 전이 실패 로그는 missionId와 source 기준으로 throttle된다")
	void shouldLogDbTransitionFailure_throttlesByMissionAndSource() {
		assertThat(gate.shouldLogDbTransitionFailure(5001L, "TIMEOUT", 1_000L)).isTrue();
		assertThat(gate.shouldLogDbTransitionFailure(5001L, "TIMEOUT", 20_000L)).isFalse();
		assertThat(gate.shouldLogDbTransitionFailure(5001L, "TIMEOUT", 31_000L)).isTrue();
		assertThat(gate.shouldLogDbTransitionFailure(5001L, "MISSIONLESS_HW_ERROR", 32_000L)).isTrue();
	}

	@Test
	@DisplayName("scheduler scan 실패 로그는 전역 60초 window로 throttle된다")
	void shouldLogSchedulerScanFailure_throttlesGlobally() {
		assertThat(gate.shouldLogSchedulerScanFailure(1_000L)).isTrue();
		assertThat(gate.shouldLogSchedulerScanFailure(30_000L)).isFalse();
		assertThat(gate.shouldLogSchedulerScanFailure(61_000L)).isTrue();
	}
}
