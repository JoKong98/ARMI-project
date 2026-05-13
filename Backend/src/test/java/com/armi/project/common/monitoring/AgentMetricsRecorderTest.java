package com.armi.project.common.monitoring;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.agent.exception.AgentClientFailureType;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

class AgentMetricsRecorderTest {

	@Test
	@DisplayName("Agent metrics are recorded with bounded labels")
	void recordAgentMetrics() {
		SimpleMeterRegistry registry = new SimpleMeterRegistry();
		AgentMetricsRecorder recorder = new AgentMetricsRecorder(registry);

		recorder.recordRequest("plan");
		recorder.recordSuccess("plan");
		recorder.recordError("plan", AgentClientFailureType.AGENT_TIMEOUT);
		recorder.recordTimeout("plan");
		recorder.recordLatency("plan", 1_000_000);

		assertThat(registry.counter("armi_agent_request", "operation", "plan").count()).isEqualTo(1);
		assertThat(registry.counter("armi_agent_success", "operation", "plan").count()).isEqualTo(1);
		assertThat(registry.counter("armi_agent_error", "operation", "plan", "errorCode", "AGENT_TIMEOUT").count())
			.isEqualTo(1);
		assertThat(registry.counter("armi_agent_timeout", "operation", "plan").count()).isEqualTo(1);
		assertThat(registry.timer("armi_agent_latency", "operation", "plan").count()).isEqualTo(1);
	}
}
