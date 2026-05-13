package com.armi.project.common.monitoring;

import java.time.Instant;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.stereotype.Component;

import com.armi.project.controlpc.dto.ControlPcTaskEvent;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

@Component
public class ControlPcMetricsRecorder {

	private final MeterRegistry meterRegistry;
	private final ConcurrentHashMap<String, AtomicInteger> readyByRobot = new ConcurrentHashMap<>();
	private final ConcurrentHashMap<String, AtomicInteger> connectedByRobot = new ConcurrentHashMap<>();
	private final ConcurrentHashMap<String, AtomicLong> lastSeenByRobot = new ConcurrentHashMap<>();

	public ControlPcMetricsRecorder(MeterRegistry meterRegistry) {
		this.meterRegistry = meterRegistry;
	}

	public void recordStreamConnected(String robotId) {
		String normalizedRobotId = normalize(robotId);
		readyGauge(normalizedRobotId).set(1);
		connectedGauge(normalizedRobotId).set(1);
		lastSeenGauge(normalizedRobotId).set(nowEpochSeconds());
	}

	public void recordStreamDisconnected(String robotId) {
		String normalizedRobotId = normalize(robotId);
		readyGauge(normalizedRobotId).set(0);
		connectedGauge(normalizedRobotId).set(0);
	}

	public void recordTaskEvent(ControlPcTaskEvent event) {
		String robotId = normalize(event == null ? null : event.robotId());
		String taskStatus = normalize(event == null ? null : event.taskStatus());
		String errorCode = normalize(event == null ? null : event.errorCode());

		lastSeenGauge(robotId).set(nowEpochSeconds());
		counter("armi_robot_task", "robotId", robotId, "taskStatus", taskStatus).increment();
		if (!"unknown".equals(errorCode)) {
			counter("armi_robot_error", "robotId", robotId, "errorCode", errorCode).increment();
		}
		if ("SAFETY_STOP".equalsIgnoreCase(taskStatus)) {
			counter("armi_robot_safety_stop", "robotId", robotId).increment();
		}
		if (event != null && event.executionTimeMs() != null && event.executionTimeMs() >= 0) {
			Timer.builder("armi_robot_execution_time")
				.description("ARMI robot task execution time")
				.tag("robotId", robotId)
				.tag("taskStatus", taskStatus)
				.register(meterRegistry)
				.record(event.executionTimeMs(), TimeUnit.MILLISECONDS);
		}
	}

	private AtomicInteger readyGauge(String robotId) {
		return readyByRobot.computeIfAbsent(robotId, key -> {
			AtomicInteger value = new AtomicInteger(0);
			Gauge.builder("armi_controlpc_health_ready", value, AtomicInteger::get)
				.tag("robotId", key)
				.register(meterRegistry);
			return value;
		});
	}

	private AtomicInteger connectedGauge(String robotId) {
		return connectedByRobot.computeIfAbsent(robotId, key -> {
			AtomicInteger value = new AtomicInteger(0);
			Gauge.builder("armi_controlpc_grpc_stream_connected", value, AtomicInteger::get)
				.tag("robotId", key)
				.register(meterRegistry);
			return value;
		});
	}

	private AtomicLong lastSeenGauge(String robotId) {
		return lastSeenByRobot.computeIfAbsent(robotId, key -> {
			AtomicLong value = new AtomicLong(0);
			Gauge.builder("armi_controlpc_last_seen_timestamp", value, AtomicLong::get)
				.tag("robotId", key)
				.register(meterRegistry);
			return value;
		});
	}

	private Counter counter(String name, String... tags) {
		return Counter.builder(name)
			.tags(tags)
			.register(meterRegistry);
	}

	private long nowEpochSeconds() {
		return Instant.now().getEpochSecond();
	}

	private String normalize(String value) {
		if (value == null || value.isBlank()) {
			return "unknown";
		}
		return value;
	}
}
