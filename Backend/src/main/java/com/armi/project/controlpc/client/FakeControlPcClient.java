package com.armi.project.controlpc.client;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

import com.armi.project.controlpc.dto.ControlHealthResult;
import com.armi.project.controlpc.dto.ControlSubmitResult;
import com.armi.project.controlpc.dto.ControlTaskCommand;
import com.armi.project.controlpc.dto.EmergencyStopCommand;

@Component
@Profile({"local", "dev", "test"})
public class FakeControlPcClient implements ControlPcClient {

	private static final Logger log = LoggerFactory.getLogger(FakeControlPcClient.class);

	@Override
	public ControlHealthResult health() {
		return new ControlHealthResult(true, "Fake Control PC is ready.");
	}

	@Override
	public ControlSubmitResult submitTask(ControlTaskCommand command) {
		log.info("Fake Control PC submitTask command={}", command);
		return new ControlSubmitResult(
			true,
			"SUCCESS",
			"COMPLETED",
			null,
			"Fake Control PC accepted task.",
			null,
			null,
			null,
			null,
			0,
			0L,
			null,
			null,
			null,
			null
		);
	}

	@Override
	public ControlSubmitResult emergencyStop(EmergencyStopCommand command) {
		log.info("Fake Control PC emergencyStop command={}", command);
		return new ControlSubmitResult(
			true,
			"SUCCESS",
			"SAFETY_STOP",
			"ESTOP_TRIGGERED",
			"Fake Control PC accepted emergency stop.",
			null,
			null,
			null,
			null,
			0,
			0L,
			null,
			null,
			null,
			null
		);
	}
}
