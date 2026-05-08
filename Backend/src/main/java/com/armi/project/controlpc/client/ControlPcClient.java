package com.armi.project.controlpc.client;

import com.armi.project.controlpc.dto.ControlHealthResult;
import com.armi.project.controlpc.dto.ControlSubmitResult;
import com.armi.project.controlpc.dto.ControlTaskCommand;
import com.armi.project.controlpc.dto.EmergencyStopCommand;

public interface ControlPcClient {

	ControlHealthResult health(String robotId);

	ControlSubmitResult submitTask(ControlTaskCommand command);

	ControlSubmitResult emergencyStop(EmergencyStopCommand command);
}
