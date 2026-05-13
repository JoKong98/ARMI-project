package com.armi.project.common.monitoring;

import java.util.concurrent.TimeUnit;

import org.springframework.stereotype.Component;

import com.armi.project.agent.exception.AgentClientFailureType;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

@Component
public class AgentMetricsRecorder {

	private final MeterRegistry meterRegistry;

	public AgentMetricsRecorder(MeterRegistry meterRegistry) {
		this.meterRegistry = meterRegistry;
	}

	public void recordRequest(String operation) {
		counter("armi_agent_request", "operation", operation).increment();
	}

	public void recordSuccess(String operation) {
		counter("armi_agent_success", "operation", operation).increment();
	}

	public void recordError(String operation, AgentClientFailureType failureType) {
		counter(
			"armi_agent_error",
			"operation", operation,
			"errorCode", failureType == null ? "UNKNOWN" : failureType.name()
		).increment();
	}

	public void recordTimeout(String operation) {
		counter("armi_agent_timeout", "operation", operation).increment();
	}

	public void recordLatency(String operation, long elapsedNanos) {
		Timer.builder("armi_agent_latency")
			.description("ARMI Agent client latency")
			.tag("operation", normalize(operation))
			.register(meterRegistry)
			.record(elapsedNanos, TimeUnit.NANOSECONDS);
	}

	private Counter counter(String name, String... tags) {
		String[] normalizedTags = new String[tags.length];
		for (int i = 0; i < tags.length; i += 2) {
			normalizedTags[i] = tags[i];
			normalizedTags[i + 1] = normalize(tags[i + 1]);
		}
		return Counter.builder(name)
			.tags(normalizedTags)
			.register(meterRegistry);
	}

	private String normalize(String value) {
		if (value == null || value.isBlank()) {
			return "unknown";
		}
		return value;
	}
}
