package com.armi.project.controlpc.client;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.springframework.test.util.ReflectionTestUtils.invokeMethod;

import org.junit.jupiter.api.Test;

import com.armi.project.controlpc.dto.ControlTaskCommand;
import com.armi.project.controlpc.dto.ControlTaskType;
import com.armi.project.controlpc.dto.EmergencyStopCommand;
import com.armi.project.controlpc.grpc.SubmitTaskRequest;
import com.armi.project.controlpc.stream.GrpcControlBridgeService;

class GrpcControlPcClientMappingTest {

	@Test
	void toSubmitTaskRequest_usesControlPcTaskTypeContractStrings() {
		GrpcControlPcClient client = new GrpcControlPcClient(mock(GrpcControlBridgeService.class));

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
		SubmitTaskRequest returnObjectRequest = invokeMethod(
			client,
			"toSubmitTaskRequest",
			command(ControlTaskType.RETURN_OBJECT_TO_ORIGIN)
		);

		assertThat(deliverRequest).isNotNull();
		assertThat(deliverRequest.getTaskType()).isEqualTo("PICK_AND_DELIVER");
		assertThat(returnHomeRequest).isNotNull();
		assertThat(returnHomeRequest.getTaskType()).isEqualTo("RETURN_HOME");
		assertThat(returnObjectRequest).isNotNull();
		assertThat(returnObjectRequest.getTaskType()).isEqualTo("RETURN_OBJECT_TO_ORIGIN");
	}

	@Test
	void toEmergencyStopRequest_usesSubmitTaskEmergencyStopContractString() {
		GrpcControlPcClient client = new GrpcControlPcClient(mock(GrpcControlBridgeService.class));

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
	}

	@Test
	void returnHomeSubmitTask_omitsDeliveryFields() {
		GrpcControlPcClient client = new GrpcControlPcClient(mock(GrpcControlBridgeService.class));

		SubmitTaskRequest request = invokeMethod(
			client,
			"toSubmitTaskRequest",
			returnHomeCommand()
		);

		assertThat(request).isNotNull();
		assertThat(request.getTaskType()).isEqualTo("RETURN_HOME");
		assertThat(request.getTargetItem()).isEmpty();
		assertThat(request.getDeliveryZone()).isEmpty();
		assertThat(request.hasDeliveryPosition()).isFalse();
	}

	@Test
	void returnHomeSubmitTask_setsTimeoutRetryPlanMode() {
		GrpcControlPcClient client = new GrpcControlPcClient(mock(GrpcControlBridgeService.class));

		SubmitTaskRequest request = invokeMethod(
			client,
			"toSubmitTaskRequest",
			returnHomeCommand()
		);

		assertThat(request).isNotNull();
		assertThat(request.getTimeoutSec()).isEqualTo(60);
		assertThat(request.getMaxRetries()).isZero();
		assertThat(request.getPlanOnly()).isFalse();
		assertThat(request.getPlanMode()).isEqualTo("execute");
	}

	@Test
	void returnObjectToOriginSubmitTask_setsTargetRobotAndOmitsDeliveryZoneAndPlanMode() {
		GrpcControlPcClient client = new GrpcControlPcClient(mock(GrpcControlBridgeService.class));

		SubmitTaskRequest request = invokeMethod(
			client,
			"toSubmitTaskRequest",
			returnObjectToOriginCommand()
		);

		assertThat(request).isNotNull();
		assertThat(request.getTaskType()).isEqualTo("RETURN_OBJECT_TO_ORIGIN");
		assertThat(request.getRobotId()).isEqualTo("ROBOT-01");
		assertThat(request.getTargetItem()).isEqualTo("cell_phone");
		assertThat(request.getTimeoutSec()).isEqualTo(120);
		assertThat(request.getMaxRetries()).isZero();
		assertThat(request.getPlanOnly()).isFalse();
		assertThat(request.getDeliveryZone()).isEmpty();
		assertThat(request.getPlanMode()).isEmpty();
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

	private ControlTaskCommand returnHomeCommand() {
		return new ControlTaskCommand(
			"ctrl-home",
			5010L,
			7010L,
			3001L,
			"TAB-05",
			101L,
			12L,
			"ROBOT-01",
			ControlTaskType.RETURN_HOME,
			null,
			null,
			null,
			null,
			0,
			60,
			false,
			"execute"
		);
	}

	private ControlTaskCommand returnObjectToOriginCommand() {
		return new ControlTaskCommand(
			"ctrl-put-back",
			5011L,
			7011L,
			3001L,
			"TAB-05",
			101L,
			12L,
			"ROBOT-01",
			ControlTaskType.RETURN_OBJECT_TO_ORIGIN,
			"cell_phone",
			null,
			null,
			null,
			0,
			120,
			false,
			null
		);
	}
}
