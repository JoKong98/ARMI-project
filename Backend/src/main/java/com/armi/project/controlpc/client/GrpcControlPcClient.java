package com.armi.project.controlpc.client;

import java.util.concurrent.TimeUnit;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.controlpc.config.ControlPcProperties;
import com.armi.project.controlpc.dto.ControlHealthResult;
import com.armi.project.controlpc.dto.ControlSubmitResult;
import com.armi.project.controlpc.dto.ControlTaskCommand;
import com.armi.project.controlpc.dto.ControlTaskType;
import com.armi.project.controlpc.dto.EmergencyStopCommand;
import com.armi.project.controlpc.grpc.ControlTaskServiceGrpc;
import com.armi.project.controlpc.grpc.ControlTaskServiceGrpc.ControlTaskServiceBlockingStub;
import com.armi.project.controlpc.grpc.HealthRequest;
import com.armi.project.controlpc.grpc.HealthResponse;
import com.armi.project.controlpc.grpc.Point;
import com.armi.project.controlpc.grpc.SubmitTaskRequest;
import com.armi.project.controlpc.grpc.SubmitTaskResponse;

import io.grpc.ManagedChannel;
import io.grpc.ManagedChannelBuilder;
import io.grpc.StatusRuntimeException;
import jakarta.annotation.PreDestroy;
import lombok.extern.slf4j.Slf4j;

@Component
@Profile("prod")
@Slf4j
public class GrpcControlPcClient implements ControlPcClient {

	private static final String EMERGENCY_STOP_TASK_TYPE = "EMERGENCY_STOP";

	private final ManagedChannel channel;
	private final ControlTaskServiceBlockingStub stub;
	private final long connectTimeoutMs;

	public GrpcControlPcClient(ControlPcProperties properties) {
		this.channel = ManagedChannelBuilder
			.forTarget(properties.address())
			.usePlaintext()
			.build();
		this.stub = ControlTaskServiceGrpc.newBlockingStub(channel);
		this.connectTimeoutMs = properties.connectTimeout() != null
			? properties.connectTimeout().toMillis()
			: 3000L;
	}

	@Override
	public ControlHealthResult health() {
		try {
			HealthResponse response = stubWithDeadline().health(HealthRequest.newBuilder().build());
			return new ControlHealthResult(response.getReady(), response.getMessage());
		} catch (StatusRuntimeException e) {
			log.warn("Control PC health 확인 실패: {}", e.getMessage());
			return new ControlHealthResult(false, "gRPC 연결 실패: " + e.getStatus().getCode());
		}
	}

	@Override
	public ControlSubmitResult submitTask(ControlTaskCommand command) {
		try {
			SubmitTaskRequest request = toSubmitTaskRequest(command);
			SubmitTaskResponse response = stubWithDeadline().submitTask(request);
			return toControlSubmitResult(response);
		} catch (StatusRuntimeException e) {
			log.warn("Control PC submitTask 실패: {}", e.getMessage());
			return toFailureResult(e);
		}
	}

	@Override
	public ControlSubmitResult emergencyStop(EmergencyStopCommand command) {
		try {
			SubmitTaskResponse response = stubWithDeadline().submitTask(toEmergencyStopRequest(command));
			return toControlSubmitResult(response);
		} catch (StatusRuntimeException e) {
			log.warn("Control PC emergencyStop 실패: {}", e.getMessage());
			return toFailureResult(e);
		}
	}

	@PreDestroy
	public void shutdown() {
		try {
			channel.shutdown().awaitTermination(5, TimeUnit.SECONDS);
		} catch (InterruptedException e) {
			Thread.currentThread().interrupt();
			channel.shutdownNow();
		}
	}

	private ControlTaskServiceBlockingStub stubWithDeadline() {
		return stub.withDeadlineAfter(connectTimeoutMs, TimeUnit.MILLISECONDS);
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
			.setTaskType(EMERGENCY_STOP_TASK_TYPE);
		if (command.timeoutSec() != null) {
			builder.setTimeoutSec(command.timeoutSec());
		}
		if (command.maxRetries() != null) {
			builder.setMaxRetries(command.maxRetries());
		}
		return builder.build();
	}

	private ControlSubmitResult toControlSubmitResult(SubmitTaskResponse response) {
		return new ControlSubmitResult(
			response.getAccepted(),
			emptyToNull(response.getControlRequestId()),
			emptyToNull(response.getTaskStatus()),
			emptyToNull(response.getMessage()),
			emptyToNull(response.getErrorCode())
		);
	}

	private ControlSubmitResult toFailureResult(StatusRuntimeException e) {
		return new ControlSubmitResult(
			false,
			null,
			null,
			"gRPC 호출 실패: " + e.getMessage(),
			e.getStatus().getCode().name()
		);
	}

	private String nullToEmpty(String value) {
		return value != null ? value : "";
	}

	private String emptyToNull(String value) {
		return StringUtils.hasText(value) ? value : null;
	}
}
