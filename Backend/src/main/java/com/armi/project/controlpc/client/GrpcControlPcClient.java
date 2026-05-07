package com.armi.project.controlpc.client;

import java.util.concurrent.TimeUnit;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.controlpc.config.ControlPcProperties;
import com.armi.project.controlpc.dto.ControlHealthResult;
import com.armi.project.controlpc.dto.ControlSubmitResult;
import com.armi.project.controlpc.dto.ControlTaskCommand;
import com.armi.project.controlpc.dto.EmergencyStopCommand;
import com.armi.project.controlpc.dto.PointCommand;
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
			SubmitTaskRequest request = SubmitTaskRequest.newBuilder()
				.setMissionId(nullToEmpty(command.missionId()))
				.setTaskType(com.armi.project.controlpc.dto.ControlTaskType.EMERGENCY_STOP.name())
				.setExecute(true)
				.build();
			SubmitTaskResponse response = stubWithDeadline().submitTask(request);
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
			.setMissionId(nullToEmpty(command.missionId()))
			.setTaskType(command.controlTaskType().name())
			.setExecute(command.execute() != null && command.execute())
			.setMaxRetries(command.maxRetries() != null ? command.maxRetries() : 0);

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
		if (StringUtils.hasText(command.planMode())) {
			builder.setPlanMode(command.planMode());
		}
		return builder.build();
	}

	private ControlSubmitResult toControlSubmitResult(SubmitTaskResponse response) {
		PointCommand selectedPosition = null;
		if (response.hasSelectedPosition()) {
			Point p = response.getSelectedPosition();
			selectedPosition = new PointCommand(p.getX(), p.getY(), p.getZ());
		}
		String selectedLabel = emptyToNull(response.getSelectedLabel());
		return new ControlSubmitResult(
			response.getSuccess(),
			emptyToNull(response.getResult()),
			emptyToNull(response.getTaskStatus()),
			emptyToNull(response.getErrorCode()),
			emptyToNull(response.getMessage()),
			selectedLabel,
			selectedLabel != null ? (double) response.getSelectedScore() : null,
			selectedPosition,
			emptyToNull(response.getSnapshotPath()),
			response.getRetryCount(),
			response.getExecutionTimeMs(),
			emptyToNull(response.getSelectedGraspType()),
			response.getSelectedGraspQuality() != 0f ? response.getSelectedGraspQuality() : null,
			emptyToNull(response.getSelectedGraspSource()),
			emptyToNull(response.getPlanMode())
		);
	}

	private ControlSubmitResult toFailureResult(StatusRuntimeException e) {
		return new ControlSubmitResult(
			false,
			null,
			null,
			e.getStatus().getCode().name(),
			"gRPC 호출 실패: " + e.getMessage(),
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

	private String nullToEmpty(String value) {
		return value != null ? value : "";
	}

	private String emptyToNull(String value) {
		return StringUtils.hasText(value) ? value : null;
	}
}
