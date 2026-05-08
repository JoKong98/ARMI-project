package com.armi.project.controlpc.stream;

import java.util.concurrent.atomic.AtomicReference;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.controlpc.dto.PointCommand;
import com.armi.project.controlpc.grpc.ControlBridgeServiceGrpc;
import com.armi.project.controlpc.grpc.ControlPcMessage;
import com.armi.project.controlpc.grpc.ControlTaskEvent;
import com.armi.project.controlpc.grpc.Point;
import com.armi.project.controlpc.grpc.SpringMessage;
import com.armi.project.controlpc.grpc.SubmitTaskRequest;
import com.armi.project.controlpc.service.ControlPcTaskEventProcessor;

import io.grpc.stub.StreamObserver;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Component
@Profile("prod")
@RequiredArgsConstructor
@Slf4j
public class GrpcControlBridgeService extends ControlBridgeServiceGrpc.ControlBridgeServiceImplBase {

	private final ControlPcTaskEventProcessor processor;

	private final AtomicReference<StreamObserver<SpringMessage>> controlPcChannel = new AtomicReference<>();

	@Override
	public StreamObserver<ControlPcMessage> openControlChannel(StreamObserver<SpringMessage> responseObserver) {
		controlPcChannel.set(responseObserver);
		log.info("Control PC 연결됨");

		return new StreamObserver<>() {
			@Override
			public void onNext(ControlPcMessage message) {
				if (message.hasTaskEvent()) {
					try {
						processor.process(fromProto(message.getTaskEvent()));
					} catch (RuntimeException e) {
						log.warn("Control PC 이벤트 처리 실패: {}", e.getMessage(), e);
					}
				}
			}

			@Override
			public void onError(Throwable t) {
				log.warn("Control PC 연결 오류: {}", t.getMessage());
				controlPcChannel.compareAndSet(responseObserver, null);
			}

			@Override
			public void onCompleted() {
				log.info("Control PC 연결 종료");
				controlPcChannel.compareAndSet(responseObserver, null);
				responseObserver.onCompleted();
			}
		};
	}

	public boolean submitTask(SubmitTaskRequest request) {
		StreamObserver<SpringMessage> channel = controlPcChannel.get();
		if (channel == null) {
			return false;
		}
		try {
			channel.onNext(SpringMessage.newBuilder().setSubmitTask(request).build());
			return true;
		} catch (RuntimeException e) {
			log.warn("Control PC submitTask 전송 실패: {}", e.getMessage());
			controlPcChannel.compareAndSet(channel, null);
			return false;
		}
	}

	public boolean isConnected() {
		return controlPcChannel.get() != null;
	}

	private ControlPcTaskEvent fromProto(ControlTaskEvent proto) {
		PointCommand selectedPosition = null;
		if (proto.hasSelectedPosition()) {
			Point p = proto.getSelectedPosition();
			selectedPosition = new PointCommand(p.getX(), p.getY(), p.getZ());
		}
		return new ControlPcTaskEvent(
			proto.getMissionId() != 0L ? proto.getMissionId() : null,
			emptyToNull(proto.getRobotId()),
			emptyToNull(proto.getTaskType()),
			emptyToNull(proto.getTaskStatus()),
			emptyToNull(proto.getCurrentStep()),
			Math.round(proto.getProgressPercent()),
			emptyToNull(proto.getMessage()),
			emptyToNull(proto.getErrorCode()),
			failReasonFrom(proto),
			emptyToNull(proto.getResult()),
			proto.getRetryCount(),
			proto.getTimestampUnixMs() != 0L ? proto.getTimestampUnixMs() : null,
			emptyToNull(proto.getSelectedLabel()),
			proto.getSelectedScore() != 0f ? proto.getSelectedScore() : null,
			selectedPosition,
			emptyToNull(proto.getSnapshotPath()),
			emptyToNull(proto.getControlRequestId()),
			emptyToNull(proto.getSelectedGraspType()),
			proto.getSelectedGraspQuality() != 0f ? proto.getSelectedGraspQuality() : null,
			emptyToNull(proto.getSelectedGraspSource()),
			emptyToNull(proto.getPlanMode()),
			proto.getExecutionTimeMs() != 0L ? proto.getExecutionTimeMs() : null
		);
	}

	private String emptyToNull(String value) {
		return StringUtils.hasText(value) ? value : null;
	}

	private String failReasonFrom(ControlTaskEvent proto) {
		String taskStatus = emptyToNull(proto.getTaskStatus());
		if (!isFailureStatus(taskStatus)) {
			return null;
		}
		String message = emptyToNull(proto.getMessage());
		return message != null ? message : emptyToNull(proto.getErrorCode());
	}

	private boolean isFailureStatus(String taskStatus) {
		if (!StringUtils.hasText(taskStatus)) {
			return false;
		}
		return switch (taskStatus.trim().toUpperCase()) {
			case "FAILED", "CANCELED", "HW_ERROR", "SAFETY_STOP" -> true;
			default -> false;
		};
	}
}
