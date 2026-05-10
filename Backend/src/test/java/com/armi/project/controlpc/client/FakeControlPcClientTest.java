package com.armi.project.controlpc.client;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

import com.armi.project.controlpc.dto.ControlHealthResult;
import com.armi.project.controlpc.dto.ControlSubmitResult;
import com.armi.project.controlpc.dto.ControlTaskCommand;
import com.armi.project.controlpc.dto.ControlTaskType;
import com.armi.project.controlpc.dto.EmergencyStopCommand;

class FakeControlPcClientTest {

	private final FakeControlPcClient fakeControlPcClient = new FakeControlPcClient();

	@Test
	@DisplayName("Fake Control PC health는 ready true를 반환한다")
	void health_ready() {
		ControlHealthResult result = fakeControlPcClient.health("ROBOT-01");

		assertThat(result.ready()).isTrue();
		assertThat(result.message()).contains("ready");
	}

	@Test
	@DisplayName("Fake Control PC submitTask는 성공 결과를 반환한다")
	void submitTask_success() {
		ControlTaskCommand command = new ControlTaskCommand(
			"ctrl-fake-id",
			1L,
			1L,
			1L,
			"TAB-01",
			1L,
			null,
			"ROBOT-01",
			ControlTaskType.PICK_AND_DELIVER,
			"water",
			"patient_hand_zone",
			null,
			null,
			null,
			null,
			false,
			null
		);

		ControlSubmitResult result = fakeControlPcClient.submitTask(command);

		assertThat(result.accepted()).isTrue();
		assertThat(result.taskStatus()).isEqualTo("RECEIVED");
		assertThat(result.errorCode()).isNull();
	}

	@Test
	@DisplayName("Fake Control PC emergencyStop은 안전 정지 성공 결과를 반환한다")
	void emergencyStop_success() {
		EmergencyStopCommand command = new EmergencyStopCommand(
			"ctrl-fake-id",
			1L,
			1L,
			1L,
			"TAB-01",
			1L,
			null,
			"ROBOT-01",
			"test safety stop",
			null,
			null
		);

		ControlSubmitResult result = fakeControlPcClient.emergencyStop(command);

		assertThat(result.accepted()).isTrue();
		assertThat(result.taskStatus()).isEqualTo("SAFETY_STOP");
		assertThat(result.errorCode()).isEqualTo("ESTOP_TRIGGERED");
	}

	@ParameterizedTest
	@ValueSource(strings = {"local", "test"})
	@DisplayName("local/test profile에서는 FakeControlPcClient Bean이 등록된다")
	void fakeControlPcClientBean_profile(String profile) {
		new ApplicationContextRunner()
			.withUserConfiguration(FakeControlPcClient.class)
			.withPropertyValues("spring.profiles.active=" + profile)
			.run(context -> assertThat(context).hasSingleBean(ControlPcClient.class));
	}

	@ParameterizedTest
	@ValueSource(strings = {"dev", "prod"})
	@DisplayName("dev/prod profile에서는 FakeControlPcClient Bean이 등록되지 않는다")
	void fakeControlPcClientBean_notRegisteredInDevProd(String profile) {
		new ApplicationContextRunner()
			.withUserConfiguration(FakeControlPcClient.class)
			.withPropertyValues("spring.profiles.active=" + profile)
			.run(context -> assertThat(context).doesNotHaveBean(ControlPcClient.class));
}
}
