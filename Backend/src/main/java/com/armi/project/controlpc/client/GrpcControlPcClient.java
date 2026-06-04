package com.armi.project.controlpc.client;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.controlpc.dto.ControlHealthResult;
import com.armi.project.controlpc.dto.ControlSubmitResult;
import com.armi.project.controlpc.dto.ControlTaskCommand;
import com.armi.project.controlpc.dto.EmergencyStopCommand;
import com.armi.project.controlpc.grpc.Point;
import com.armi.project.controlpc.grpc.SubmitTaskRequest;
import com.armi.project.controlpc.stream.GrpcControlBridgeService;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Component
@Profile({"dev", "prod"})
@RequiredArgsConstructor
@Slf4j
public class GrpcControlPcClient implements ControlPcClient {

	private static final String DISCONNECTED_ERROR_CODE = "ROBOT_DISCONNECTED";

	private final GrpcControlBridgeService bridgeService;

	@Override
	public ControlHealthResult health(String robotId) {
		boolean connected = bridgeService.isConnected(robotId);
		return new ControlHealthResult(connected,
			connected ? "Control PC 연결됨" : "Control PC 미연결");
	}

	@Override
	public ControlSubmitResult submitTask(ControlTaskCommand command) {
		SubmitTaskRequest request = toSubmitTaskRequest(command);
		boolean sent = bridgeService.submitTask(command.robotId(), request);
		if (!sent) {
			log.warn("Control PC submitTask 전송 실패: robotId={}, Control PC 미연결", command.robotId());
			return new ControlSubmitResult(false, null, null,
				"Control PC가 연결되어 있지 않습니다.", DISCONNECTED_ERROR_CODE);
		}
		log.info(
			"Control PC submitTask 전송 완료. robotId={}, missionId={}, controlRequestId={}, taskType={}",
			command.robotId(),
			command.missionId(),
			command.controlRequestId(),
			command.controlTaskType()
		);
		return new ControlSubmitResult(true, command.controlRequestId(), "RECEIVED", null, null);
	}

	@Override
	public ControlSubmitResult emergencyStop(EmergencyStopCommand command) {
		SubmitTaskRequest request = toEmergencyStopRequest(command);
		boolean sent = bridgeService.submitTask(command.robotId(), request);
		if (!sent) {
			log.warn("Control PC emergencyStop 전송 실패: robotId={}, Control PC 미연결", command.robotId());
			return new ControlSubmitResult(false, null, null,
				"Control PC가 연결되어 있지 않습니다.", DISCONNECTED_ERROR_CODE);
		}
		return new ControlSubmitResult(true, command.controlRequestId(), "RECEIVED", null, null);
	}

	private SubmitTaskRequest toSubmitTaskRequest(ControlTaskCommand command) {
		SubmitTaskRequest.Builder builder = SubmitTaskRequest.newBuilder()
			.setControlRequestId(nullToEmpty(command.controlRequestId()))
			.setMissionId(command.missionId() != null ? command.missionId() : 0L)
			.setRequestId(command.requestId() != null ? command.requestId() : 0L)
			.setSessionId(command.sessionId() != null ? command.sessionId() : 0L)
			.setTabletId(nullToEmpty(command.tabletId()))
			.setPatientId(command.patientId() != null ? command.patientId() : 0L)
			.setBedStationId(command.bedStationId() != null ? command.bedStationId() : 0L)
			.setRobotId(nullToEmpty(command.robotId()))
			.setTaskType(command.controlTaskType().name())
			.setPlanOnly(command.planOnly() != null && command.planOnly());

		if (StringUtils.hasText(command.targetItem())) {
			builder.setTargetItem(command.targetItem());
		}
		if (StringUtils.hasText(command.deliveryZone())) {
			builder.setDeliveryZone(command.deliveryZone());
		}
		if (command.deliveryPosition() != null) {
			builder.setDeliveryPosition(Point.newBuilder()
				.setX(command.deliveryPosition().x())
				.setY(command.deliveryPosition().y())
				.setZ(command.deliveryPosition().z())
				.build());
		}
		if (command.deliveryZIsSurface() != null) {
			builder.setDeliveryZIsSurface(command.deliveryZIsSurface());
		}
		if (command.timeoutSec() != null) {
			builder.setTimeoutSec(command.timeoutSec());
		}
		if (command.maxRetries() != null) {
			builder.setMaxRetries(command.maxRetries());
		}
		if (StringUtils.hasText(command.planMode())) {
			builder.setPlanMode(command.planMode());
		}
		return builder.build();
	}

	private SubmitTaskRequest toEmergencyStopRequest(EmergencyStopCommand command) {
		SubmitTaskRequest.Builder builder = SubmitTaskRequest.newBuilder()
			.setControlRequestId(nullToEmpty(command.controlRequestId()))
			.setMissionId(command.missionId() != null ? command.missionId() : 0L)
			.setRequestId(command.requestId() != null ? command.requestId() : 0L)
			.setSessionId(command.sessionId() != null ? command.sessionId() : 0L)
			.setTabletId(nullToEmpty(command.tabletId()))
			.setPatientId(command.patientId() != null ? command.patientId() : 0L)
			.setBedStationId(command.bedStationId() != null ? command.bedStationId() : 0L)
			.setRobotId(nullToEmpty(command.robotId()))
			.setTaskType(com.armi.project.controlpc.dto.ControlTaskType.EMERGENCY_STOP.name());
		if (command.timeoutSec() != null) {
			builder.setTimeoutSec(command.timeoutSec());
		}
		if (command.maxRetries() != null) {
			builder.setMaxRetries(command.maxRetries());
		}
		return builder.build();
	}

	private String nullToEmpty(String value) {
		return value != null ? value : "";
	}
}
