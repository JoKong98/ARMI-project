package com.armi.project.controlpc.controller;

import java.util.UUID;

import org.springframework.context.annotation.Profile;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.controlpc.grpc.SubmitTaskRequest;
import com.armi.project.controlpc.stream.GrpcControlBridgeService;

import lombok.RequiredArgsConstructor;

@RestController
@Profile("dev")
@RequiredArgsConstructor
@RequestMapping("/internal/dev/grpc")
public class DevGrpcSubmitTaskController {

	private final GrpcControlBridgeService bridgeService;

	record SubmitTaskMockRequest(
		String robotId,
		String taskType,
		Long missionId,
		Long requestId,
		Long sessionId,
		String tabletId,
		Long patientId,
		Long bedStationId,
		String targetItem,
		String deliveryZone,
		Integer timeoutSec,
		Integer maxRetries
	) {}

	record SubmitTaskMockResponse(boolean sent, String controlRequestId, String message) {}

	@PostMapping("/submit-task")
	public ResponseEntity<SubmitTaskMockResponse> submitTask(@RequestBody SubmitTaskMockRequest request) {
		String controlRequestId = "dev-ctrl-" + UUID.randomUUID().toString().replace("-", "");

		SubmitTaskRequest grpcRequest = SubmitTaskRequest.newBuilder()
			.setControlRequestId(controlRequestId)
			.setRobotId(nullToEmpty(request.robotId()))
			.setTaskType(nullToEmpty(request.taskType()))
			.setMissionId(request.missionId() != null ? request.missionId() : 0L)
			.setRequestId(request.requestId() != null ? request.requestId() : 0L)
			.setSessionId(request.sessionId() != null ? request.sessionId() : 0L)
			.setTabletId(nullToEmpty(request.tabletId()))
			.setPatientId(request.patientId() != null ? request.patientId() : 0L)
			.setBedStationId(request.bedStationId() != null ? request.bedStationId() : 0L)
			.setTargetItem(nullToEmpty(request.targetItem()))
			.setDeliveryZone(nullToEmpty(request.deliveryZone()))
			.setTimeoutSec(request.timeoutSec() != null ? request.timeoutSec() : 30)
			.setMaxRetries(request.maxRetries() != null ? request.maxRetries() : 1)
			.build();

		boolean sent = bridgeService.submitTask(request.robotId(), grpcRequest);

		if (!sent) {
			return ResponseEntity.ok(new SubmitTaskMockResponse(false, null,
				"Control PC 미연결: robotId=" + request.robotId()));
		}
		return ResponseEntity.ok(new SubmitTaskMockResponse(true, controlRequestId,
			"SubmitTaskRequest 전송 완료"));
	}

	private String nullToEmpty(String value) {
		return value != null ? value : "";
	}
}
