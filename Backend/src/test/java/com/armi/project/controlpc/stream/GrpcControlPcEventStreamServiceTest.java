package com.armi.project.controlpc.stream;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.springframework.test.util.ReflectionTestUtils.invokeMethod;

import java.time.Duration;

import org.junit.jupiter.api.Test;

import com.armi.project.controlpc.config.ControlPcProperties;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.controlpc.grpc.ControlTaskEvent;
import com.armi.project.controlpc.service.ControlPcTaskEventProcessor;

class GrpcControlPcEventStreamServiceTest {

	@Test
	void fromProto_preservesZeroProgressPercent() {
		GrpcControlPcEventStreamService service = new GrpcControlPcEventStreamService(
			new ControlPcProperties("localhost:1", Duration.ofSeconds(1), "ROBOT-01"),
			mock(ControlPcTaskEventProcessor.class)
		);
		try {
			ControlTaskEvent proto = ControlTaskEvent.newBuilder()
				.setMissionId(5001L)
				.setRobotId("ROBOT-01")
				.setTaskStatus("EXECUTING")
				.setProgressPercent(0f)
				.build();

			ControlPcTaskEvent event = invokeMethod(service, "fromProto", proto);

			assertThat(event).isNotNull();
			assertThat(event.progressPercent()).isZero();
		} finally {
			service.stop();
		}
	}

	@Test
	void fromProto_preservesZeroRetryCountAndDerivesFailReason() {
		GrpcControlPcEventStreamService service = new GrpcControlPcEventStreamService(
			new ControlPcProperties("localhost:1", Duration.ofSeconds(1), "ROBOT-01"),
			mock(ControlPcTaskEventProcessor.class)
		);
		try {
			ControlTaskEvent proto = ControlTaskEvent.newBuilder()
				.setMissionId(5001L)
				.setRobotId("ROBOT-01")
				.setTaskStatus("FAILED")
				.setMessage("control timeout")
				.setErrorCode("CONTROL_TIMEOUT")
				.setRetryCount(0)
				.build();

			ControlPcTaskEvent event = invokeMethod(service, "fromProto", proto);

			assertThat(event).isNotNull();
			assertThat(event.retryCount()).isZero();
			assertThat(event.failReason()).isEqualTo("control timeout");
		} finally {
			service.stop();
		}
	}
}
