package com.armi.project.controlpc.client;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.util.ReflectionTestUtils.invokeMethod;

import java.time.Duration;

import org.junit.jupiter.api.Test;

import com.armi.project.controlpc.config.ControlPcProperties;
import com.armi.project.controlpc.dto.ControlTaskCommand;
import com.armi.project.controlpc.dto.ControlTaskType;
import com.armi.project.controlpc.dto.EmergencyStopCommand;
import com.armi.project.controlpc.grpc.SubmitTaskRequest;

class GrpcControlPcClientMappingTest {

	@Test
	void toSubmitTaskRequest_usesControlPcTaskTypeContractStrings() {
		GrpcControlPcClient client = new GrpcControlPcClient(
			new ControlPcProperties("localhost:1", Duration.ofSeconds(1), "ROBOT-01")
		);
		try {
			SubmitTaskRequest deliverRequest = invokeMethod(
				client,
				"toSubmitTaskRequest",
				command(ControlTaskType.PICK_AND_DELIVER)
			);
			SubmitTaskRequest returnHomeRequest = invokeMethod(
				client,
				"toSubmitTaskRequest",
				command(ControlTaskType.RETURN_HOME)
			);

			assertThat(deliverRequest).isNotNull();
			assertThat(deliverRequest.getTaskType()).isEqualTo("PICK_AND_DELIVER");
			assertThat(returnHomeRequest).isNotNull();
			assertThat(returnHomeRequest.getTaskType()).isEqualTo("RETURN_HOME");
		} finally {
			client.shutdown();
		}
	}

	@Test
	void toEmergencyStopRequest_usesSubmitTaskEmergencyStopContractString() {
		GrpcControlPcClient client = new GrpcControlPcClient(
			new ControlPcProperties("localhost:1", Duration.ofSeconds(1), "ROBOT-01")
		);
		try {
			SubmitTaskRequest request = invokeMethod(
				client,
				"toEmergencyStopRequest",
				new EmergencyStopCommand(
					"ctrl-stop",
					5001L,
					7001L,
					3001L,
					"TAB-05",
					101L,
					12L,
					"ROBOT-01",
					"stop",
					1,
					0
				)
			);

			assertThat(request).isNotNull();
			assertThat(request.getTaskType()).isEqualTo("EMERGENCY_STOP");
			assertThat(request.getTimeoutSec()).isEqualTo(1);
			assertThat(request.getMaxRetries()).isZero();
		} finally {
			client.shutdown();
		}
	}

	private ControlTaskCommand command(ControlTaskType controlTaskType) {
		return new ControlTaskCommand(
			"ctrl-1",
			5001L,
			7001L,
			3001L,
			"TAB-05",
			101L,
			12L,
			"ROBOT-01",
			controlTaskType,
			"water",
			"PATIENT_REACHABLE_AREA",
			null,
			null,
			1,
			3,
			false,
			null
		);
	}
}
