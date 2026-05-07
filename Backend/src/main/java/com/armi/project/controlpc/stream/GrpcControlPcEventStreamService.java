package com.armi.project.controlpc.stream;

import java.util.Iterator;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.annotation.Profile;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import com.armi.project.controlpc.config.ControlPcProperties;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.controlpc.dto.PointCommand;
import com.armi.project.controlpc.grpc.ControlTaskEvent;
import com.armi.project.controlpc.grpc.ControlTaskServiceGrpc;
import com.armi.project.controlpc.grpc.ControlTaskServiceGrpc.ControlTaskServiceBlockingStub;
import com.armi.project.controlpc.grpc.Point;
import com.armi.project.controlpc.grpc.StreamTaskEventsRequest;
import com.armi.project.controlpc.service.ControlPcTaskEventProcessor;

import io.grpc.ManagedChannel;
import io.grpc.ManagedChannelBuilder;
import io.grpc.StatusRuntimeException;
import jakarta.annotation.PreDestroy;
import lombok.extern.slf4j.Slf4j;

@Service
@Profile("prod")
@Slf4j
public class GrpcControlPcEventStreamService {

	private static final long RECONNECT_DELAY_MS = 5_000L;

	private final ControlPcTaskEventProcessor processor;
	private final String robotId;
	private final ManagedChannel channel;
	private final ControlTaskServiceBlockingStub stub;
	private final AtomicBoolean running = new AtomicBoolean(false);

	public GrpcControlPcEventStreamService(ControlPcProperties properties, ControlPcTaskEventProcessor processor) {
		this.processor = processor;
		this.robotId = properties.robotId();
		this.channel = ManagedChannelBuilder
			.forTarget(properties.address())
			.usePlaintext()
			.build();
		this.stub = ControlTaskServiceGrpc.newBlockingStub(channel);
	}

	@EventListener(ApplicationReadyEvent.class)
	public void startStreaming() {
		if (!StringUtils.hasText(robotId)) {
			log.warn("CONTROL_PC_ROBOT_ID가 설정되지 않아 StreamTaskEvents 구독을 시작하지 않습니다.");
			return;
		}
		running.set(true);
		Thread.ofVirtual().name("grpc-event-stream").start(this::streamLoop);
		log.info("StreamTaskEvents 구독 시작: robotId={}", robotId);
	}

	@PreDestroy
	public void stop() {
		running.set(false);
		try {
			channel.shutdown().awaitTermination(5, TimeUnit.SECONDS);
		} catch (InterruptedException e) {
			Thread.currentThread().interrupt();
			channel.shutdownNow();
		}
	}

	private void streamLoop() {
		while (running.get()) {
			try {
				StreamTaskEventsRequest request = StreamTaskEventsRequest.newBuilder()
					.setRobotId(robotId)
					.build();
				Iterator<ControlTaskEvent> events = stub.streamTaskEvents(request);
				while (running.get() && events.hasNext()) {
					processor.process(fromProto(events.next()));
				}
				log.info("StreamTaskEvents 스트림 종료, {}ms 후 재구독...", RECONNECT_DELAY_MS);
			} catch (StatusRuntimeException e) {
				log.warn("StreamTaskEvents 연결 오류: {} — {}ms 후 재연결...", e.getMessage(), RECONNECT_DELAY_MS);
			} catch (RuntimeException e) {
				log.error("StreamTaskEvents 처리 중 예외 발생, {}ms 후 재시도...", RECONNECT_DELAY_MS, e);
			}
			if (running.get()) {
				sleep(RECONNECT_DELAY_MS);
			}
		}
	}

	private void sleep(long ms) {
		try {
			Thread.sleep(ms);
		} catch (InterruptedException e) {
			Thread.currentThread().interrupt();
		}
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
