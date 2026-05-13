package com.armi.project.common.monitoring;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.controlpc.dto.ControlPcTaskEvent;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

class ControlPcMetricsRecorderTest {

	@Test
	@DisplayName("Control PC stream and robot task metrics are recorded with bounded labels")
	void recordControlPcMetrics() {
		SimpleMeterRegistry registry = new SimpleMeterRegistry();
		ControlPcMetricsRecorder recorder = new ControlPcMetricsRecorder(registry);

		recorder.recordStreamConnected("ROBOT-01");
		recorder.recordTaskEvent(taskEvent("ROBOT-01", "SAFETY_STOP", "ESTOP_TRIGGERED", 1500L));
		recorder.recordStreamDisconnected("ROBOT-01");

		assertThat(registry.find("armi_controlpc_health_ready").tag("robotId", "ROBOT-01").gauge().value())
			.isZero();
		assertThat(registry.find("armi_controlpc_grpc_stream_connected").tag("robotId", "ROBOT-01").gauge().value())
			.isZero();
		assertThat(registry.find("armi_controlpc_last_seen_timestamp").tag("robotId", "ROBOT-01").gauge().value())
			.isPositive();
		assertThat(registry.counter("armi_robot_task", "robotId", "ROBOT-01", "taskStatus", "SAFETY_STOP").count())
			.isEqualTo(1);
		assertThat(registry.counter("armi_robot_error", "robotId", "ROBOT-01", "errorCode", "ESTOP_TRIGGERED").count())
			.isEqualTo(1);
		assertThat(registry.counter("armi_robot_safety_stop", "robotId", "ROBOT-01").count()).isEqualTo(1);
		assertThat(registry.timer("armi_robot_execution_time", "robotId", "ROBOT-01", "taskStatus", "SAFETY_STOP").count())
			.isEqualTo(1);
	}

	private ControlPcTaskEvent taskEvent(String robotId, String taskStatus, String errorCode, Long executionTimeMs) {
		return new ControlPcTaskEvent(
			5001L,
			robotId,
			"PICK_AND_DELIVER",
			taskStatus,
			"grasp",
			100,
			"message",
			errorCode,
			null,
			"SUCCESS",
			0,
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
			executionTimeMs
		);
	}
}
