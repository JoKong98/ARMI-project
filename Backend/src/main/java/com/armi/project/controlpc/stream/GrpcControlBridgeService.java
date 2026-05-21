package com.armi.project.controlpc.stream;

import java.time.OffsetDateTime;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.monitoring.ControlPcMetricsRecorder;
import com.armi.project.controlpc.config.ControlPcProperties;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.controlpc.dto.PointCommand;
import com.armi.project.controlpc.grpc.ConnectMessage;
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
@Profile({"dev", "prod"})
@RequiredArgsConstructor
@Slf4j
public class GrpcControlBridgeService extends ControlBridgeServiceGrpc.ControlBridgeServiceImplBase {

	private final ControlPcTaskEventProcessor processor;
	private final ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;
	private final ControlPcMetricsRecorder metricsRecorder;
	private final ControlPcProperties controlPcProperties;

	private final ConcurrentHashMap<String, StreamObserver<SpringMessage>> channels = new ConcurrentHashMap<>();
	private final ConcurrentHashMap<String, TaskEventLogSnapshot> lastTaskEventLogSnapshots = new ConcurrentHashMap<>();

	@Value("${app.control-pc.grpc.event-log-throttle-ms:3000}")
	private long eventLogThrottleMs = 3000L;

	@Override
	public StreamObserver<ControlPcMessage> openControlChannel(StreamObserver<SpringMessage> responseObserver) {
		return new StreamObserver<>() {
			private String connectedRobotId = null;

			@Override
			public void onNext(ControlPcMessage message) {
				if (message.hasConnect()) {
					connectedRobotId = handleConnect(message.getConnect(), responseObserver, connectedRobotId);
					return;
				}
				if (message.hasTaskEvent()) {
					try {
						ControlPcTaskEvent event = fromProto(message.getTaskEvent());
						connectedRobotId = registerFromTaskEventIfNeeded(event, responseObserver, connectedRobotId);
						logTaskEventReceivedThrottled(event);
						processor.process(event);
					} catch (RuntimeException e) {
						log.warn("Control PC 이벤트 처리 실패: {}", e.getMessage(), e);
					}
				}
			}

			@Override
			public void onError(Throwable t) {
				log.warn("Control PC 연결 오류: robotId={}, {}", connectedRobotId, t.getMessage());
				metricsRecorder.recordStreamDisconnected(connectedRobotId);
				removeChannel(connectedRobotId, responseObserver);
				handleDisconnect(connectedRobotId);
			}

			@Override
			public void onCompleted() {
				log.info("Control PC 연결 종료: robotId={}", connectedRobotId);
				metricsRecorder.recordStreamDisconnected(connectedRobotId);
				removeChannel(connectedRobotId, responseObserver);
				handleDisconnect(connectedRobotId);
				responseObserver.onCompleted();
			}
		};
	}

	public boolean submitTask(String robotId, SubmitTaskRequest request) {
		StreamObserver<SpringMessage> channel = channels.get(robotId);
		if (channel == null) {
			return false;
		}
		try {
			channel.onNext(SpringMessage.newBuilder().setSubmitTask(request).build());
			return true;
		} catch (RuntimeException e) {
			log.warn("Control PC submitTask 전송 실패: robotId={}, {}", robotId, e.getMessage());
			channels.remove(robotId, channel);
			return false;
		}
	}

	public boolean isConnected(String robotId) {
		return channels.containsKey(robotId);
	}

	private String handleConnect(
		ConnectMessage connect,
		StreamObserver<SpringMessage> responseObserver,
		String connectedRobotId
	) {
		String robotId = connect.getRobotId();
		if (!StringUtils.hasText(robotId)) {
			log.warn("ConnectMessage에 robotId가 없습니다.");
			return connectedRobotId;
		}
		if (StringUtils.hasText(connectedRobotId)) {
			if (connectedRobotId.equals(robotId)) {
				log.debug("Control PC connection already registered: robotId={}", robotId);
				return connectedRobotId;
			}
			log.warn(
				"Control PC connection identity mismatch. currentRobotId={}, connectRobotId={}",
				connectedRobotId,
				robotId
			);
			return connectedRobotId;
		}
		registerChannel(robotId, responseObserver, RegistrationSource.CONNECT, true);
		return robotId;
	}

	private String registerFromTaskEventIfNeeded(
		ControlPcTaskEvent event,
		StreamObserver<SpringMessage> responseObserver,
		String connectedRobotId
	) {
		String robotId = event.robotId();
		if (!StringUtils.hasText(robotId)) {
			return connectedRobotId;
		}
		if (!StringUtils.hasText(connectedRobotId)) {
			registerChannel(robotId, responseObserver, RegistrationSource.TASK_EVENT, false);
			return robotId;
		}
		if (!connectedRobotId.equals(robotId)) {
			log.warn(
				"Control PC TaskEvent identity mismatch. currentRobotId={}, eventRobotId={}, taskStatus={}, controlRequestId={}",
				connectedRobotId,
				robotId,
				event.taskStatus(),
				event.controlRequestId()
			);
		}
		return connectedRobotId;
	}

	private void registerChannel(
		String robotId,
		StreamObserver<SpringMessage> responseObserver,
		RegistrationSource source,
		boolean initializeRuntimeToIdle
	) {
		channels.put(robotId, responseObserver);
		if (source == RegistrationSource.TASK_EVENT) {
			log.info("Control PC lazy registration completed: robotId={}, source=task_event", robotId);
		} else {
			log.info("Control PC connected: robotId={}", robotId);
		}
		metricsRecorder.recordStreamConnected(robotId);
		if (initializeRuntimeToIdle) {
			initRobotRuntimeToIdle(robotId);
		}
	}

	private enum RegistrationSource {
		CONNECT,
		TASK_EVENT
	}

	private void removeChannel(String robotId, StreamObserver<SpringMessage> responseObserver) {
		if (!StringUtils.hasText(robotId)) {
			return;
		}
		channels.remove(robotId, responseObserver);
	}

	private void handleDisconnect(String robotId) {
		if (!StringUtils.hasText(robotId)) {
			return;
		}
		try {
			processor.handleRobotDisconnected(robotId);
		} catch (RuntimeException e) {
			log.warn("Control PC disconnect runtime 처리 실패: robotId={}", robotId, e);
		}
	}

	private void initRobotRuntimeToIdle(String robotId) {
		RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			log.warn("Robot runtime store bean 없음: robotId={}", robotId);
			return;
		}
		try {
			store.update(new UpdateRobotRuntimeStateCommand(
				robotId,
				RobotRuntimeStatus.IDLE,
				null,
				null,
				null,
				OffsetDateTime.now()
			));
			log.info("Robot runtime IDLE 초기화 완료: robotId={}", robotId);
		} catch (RuntimeException e) {
			log.error("Robot runtime IDLE 초기화 실패: robotId={}", robotId, e);
		}
	}

	private ControlPcTaskEvent fromProto(ControlTaskEvent proto) {
		PointCommand selectedPosition = null;
		if (proto.hasSelectedPosition()) {
			Point p = proto.getSelectedPosition();
			selectedPosition = new PointCommand(p.getX(), p.getY(), p.getZ());
		}

		Long rawTimestampUnixMs = proto.getTimestampUnixMs() != 0L ? proto.getTimestampUnixMs() : null;
		Long correctedTimestampUnixMs = rawTimestampUnixMs;
		if (rawTimestampUnixMs != null && controlPcProperties != null && controlPcProperties.grpc() != null) {
			correctedTimestampUnixMs = rawTimestampUnixMs + controlPcProperties.grpc().timestampCorrectionMs();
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
			correctedTimestampUnixMs,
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

	private void logTaskEventReceivedThrottled(ControlPcTaskEvent event) {
		long receivedAtMs = System.currentTimeMillis();
		Long receiveLagMs = event.timestampUnixMs() == null ? null : Math.max(0L, receivedAtMs - event.timestampUnixMs());
		if (shouldLogTaskEventInfo(event, receivedAtMs)) {
			log.info(
				"Control PC task_event 수신. robotId={}, missionId={}, controlRequestId={}, taskStatus={}, currentStep={}, progressPercent={}, errorCode={}, timestampUnixMs={}, receiveLagMs={}",
				event.robotId(),
				event.missionId(),
				event.controlRequestId(),
				event.taskStatus(),
				event.currentStep(),
				event.progressPercent(),
				event.errorCode(),
				event.timestampUnixMs(),
				receiveLagMs
			);
			markTaskEventInfoLogged(event, receivedAtMs);
			return;
		}
		log.debug(
			"Control PC task_event 수신. robotId={}, missionId={}, controlRequestId={}, taskStatus={}, currentStep={}, progressPercent={}, errorCode={}, timestampUnixMs={}, receiveLagMs={}",
			event.robotId(),
			event.missionId(),
			event.controlRequestId(),
			event.taskStatus(),
			event.currentStep(),
			event.progressPercent(),
			event.errorCode(),
			event.timestampUnixMs(),
			receiveLagMs
		);
	}

	private boolean shouldLogTaskEventInfo(ControlPcTaskEvent event, long receivedAtMs) {
		TaskEventLogSnapshot last = lastTaskEventLogSnapshots.get(logThrottleKey(event));
		if (last == null) {
			return true;
		}
		if (last.hasImportantChange(event)) {
			return true;
		}
		return receivedAtMs - last.loggedAtMs() >= eventLogThrottleMillis();
	}

	private void markTaskEventInfoLogged(ControlPcTaskEvent event, long receivedAtMs) {
		lastTaskEventLogSnapshots.put(logThrottleKey(event), TaskEventLogSnapshot.from(event, receivedAtMs));
	}

	private String logThrottleKey(ControlPcTaskEvent event) {
		if (StringUtils.hasText(event.controlRequestId())) {
			return "controlRequestId:" + event.controlRequestId();
		}
		if (event.missionId() != null && event.missionId() != 0L) {
			return "missionId:" + event.missionId();
		}
		if (StringUtils.hasText(event.robotId())) {
			return "robotId:" + event.robotId();
		}
		return "unknown";
	}

	private long eventLogThrottleMillis() {
		return Math.max(0L, eventLogThrottleMs);
	}

	private record TaskEventLogSnapshot(
		String taskStatus,
		String currentStep,
		Integer progressPercent,
		String errorCode,
		Integer retryCount,
		long loggedAtMs
	) {

		static TaskEventLogSnapshot from(ControlPcTaskEvent event, long loggedAtMs) {
			return new TaskEventLogSnapshot(
				normalize(event.taskStatus()),
				event.currentStep(),
				event.progressPercent(),
				event.errorCode(),
				event.retryCount(),
				loggedAtMs
			);
		}

		boolean hasImportantChange(ControlPcTaskEvent event) {
			return !same(taskStatus, normalize(event.taskStatus()))
				|| !same(currentStep, event.currentStep())
				|| !same(errorCode, event.errorCode())
				|| !same(retryCount, event.retryCount());
		}

		private static String normalize(String value) {
			return StringUtils.hasText(value) ? value.trim().toUpperCase() : "";
		}

		private static boolean same(Object left, Object right) {
			return left == null ? right == null : left.equals(right);
		}
	}

	private boolean isImportantTaskStatus(String taskStatus) {
		if (!StringUtils.hasText(taskStatus)) {
			return false;
		}
		return switch (taskStatus.trim().toUpperCase()) {
			case "COMPLETED", "FAILED", "CANCELED", "HW_ERROR", "SAFETY_STOP" -> true;
			default -> false;
		};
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
