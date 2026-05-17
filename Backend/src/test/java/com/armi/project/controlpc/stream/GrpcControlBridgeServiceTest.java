package com.armi.project.controlpc.stream;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.data.redis.core.StringRedisTemplate;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.armi.project.common.monitoring.ControlPcMetricsRecorder;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.common.runtime.redis.RedisMissionRuntimeStateStore;
import com.armi.project.common.runtime.redis.RedisNurseCallRuntimeStateStore;
import com.armi.project.common.runtime.redis.RedisRobotRuntimeStateStore;
import com.armi.project.common.runtime.redis.RedisTabletRuntimeStateStore;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.NurseCallRuntimeStateStore;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.controlpc.config.ControlPcProperties;
import com.armi.project.controlpc.grpc.ConnectMessage;
import com.armi.project.controlpc.grpc.ControlPcMessage;
import com.armi.project.controlpc.grpc.ControlTaskEvent;
import com.armi.project.controlpc.grpc.SpringMessage;
import com.armi.project.controlpc.grpc.SubmitTaskRequest;
import com.armi.project.controlpc.service.ControlPcTaskEventProcessor;
import com.armi.project.controlpc.store.ControlRequestMapStore;
import com.armi.project.controlpc.store.RedisControlRequestMapStore;

import io.grpc.stub.StreamObserver;

class GrpcControlBridgeServiceTest {

	@Test
	@DisplayName("dev profile registers Redis runtime stores for GrpcControlBridgeService")
	void context_devProfile_registersRedisRuntimeStores() {
		new ApplicationContextRunner()
			.withPropertyValues("spring.profiles.active=dev")
			.withBean(StringRedisTemplate.class, () -> mock(StringRedisTemplate.class))
			.withBean(ObjectMapper.class, ObjectMapper::new)
			.withBean(ControlPcTaskEventProcessor.class, () -> mock(ControlPcTaskEventProcessor.class))
			.withBean(ControlPcMetricsRecorder.class, () -> mock(ControlPcMetricsRecorder.class))
			.withBean(ControlPcProperties.class, () -> new ControlPcProperties(null, null, null, 120000L, new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L)))
			.withUserConfiguration(
				RedisMissionRuntimeStateStore.class,
				RedisNurseCallRuntimeStateStore.class,
				RedisRobotRuntimeStateStore.class,
				RedisTabletRuntimeStateStore.class,
				RedisControlRequestMapStore.class,
				GrpcControlBridgeService.class
			)
			.run(context -> {
				assertThat(context).hasSingleBean(MissionRuntimeStateStore.class);
				assertThat(context).hasSingleBean(NurseCallRuntimeStateStore.class);
				assertThat(context).hasSingleBean(RobotRuntimeStateStore.class);
				assertThat(context).hasSingleBean(TabletRuntimeStateStore.class);
				assertThat(context).hasSingleBean(ControlRequestMapStore.class);
				assertThat(context).hasSingleBean(GrpcControlBridgeService.class);
			});
	}

	@Test
	@DisplayName("Control PC connect initializes robot runtime to IDLE")
	void openControlChannel_connect_initializesRobotRuntimeToIdle() {
		ControlPcTaskEventProcessor processor = mock(ControlPcTaskEventProcessor.class);
		ObjectProvider<RobotRuntimeStateStore> storeProvider = mock(ObjectProvider.class);
		RobotRuntimeStateStore store = mock(RobotRuntimeStateStore.class);
		when(storeProvider.getIfAvailable()).thenReturn(store);
		ControlPcMetricsRecorder metricsRecorder = mock(ControlPcMetricsRecorder.class);
		ControlPcProperties controlPcProperties = new ControlPcProperties(null, null, null, 120000L, new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L));
		GrpcControlBridgeService service = new GrpcControlBridgeService(processor, storeProvider, metricsRecorder, controlPcProperties);
		StreamObserver<SpringMessage> responseObserver = mock(StreamObserver.class);
		StreamObserver<ControlPcMessage> requestObserver = service.openControlChannel(responseObserver);

		requestObserver.onNext(connectMessage("ROBOT-01"));

		ArgumentCaptor<UpdateRobotRuntimeStateCommand> captor =
			ArgumentCaptor.forClass(UpdateRobotRuntimeStateCommand.class);
		verify(store).update(captor.capture());
		assertThat(captor.getValue().robotId()).isEqualTo("ROBOT-01");
		assertThat(captor.getValue().robotStatus()).isEqualTo(RobotRuntimeStatus.IDLE);
		assertThat(captor.getValue().currentMissionId()).isNull();
	}

	@Test
	@DisplayName("onError removes stream and delegates robot disconnect handling")
	void openControlChannel_onError_handlesRobotDisconnect() {
		ControlPcTaskEventProcessor processor = mock(ControlPcTaskEventProcessor.class);
		ObjectProvider<RobotRuntimeStateStore> storeProvider = mock(ObjectProvider.class);
		ControlPcMetricsRecorder metricsRecorder = mock(ControlPcMetricsRecorder.class);
		ControlPcProperties controlPcProperties = new ControlPcProperties(null, null, null, 120000L, new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L));
		GrpcControlBridgeService service = new GrpcControlBridgeService(processor, storeProvider, metricsRecorder, controlPcProperties);
		StreamObserver<SpringMessage> responseObserver = mock(StreamObserver.class);
		StreamObserver<ControlPcMessage> requestObserver = service.openControlChannel(responseObserver);

		requestObserver.onNext(connectMessage("ROBOT-01"));
		requestObserver.onError(new IllegalStateException("stream closed"));

		verify(processor).handleRobotDisconnected("ROBOT-01");
	}

	@Test
	@DisplayName("onCompleted removes stream and delegates robot disconnect handling")
	void openControlChannel_onCompleted_handlesRobotDisconnect() {
		ControlPcTaskEventProcessor processor = mock(ControlPcTaskEventProcessor.class);
		ObjectProvider<RobotRuntimeStateStore> storeProvider = mock(ObjectProvider.class);
		when(storeProvider.getIfAvailable()).thenReturn(null);
		ControlPcMetricsRecorder metricsRecorder = mock(ControlPcMetricsRecorder.class);
		ControlPcProperties controlPcProperties = new ControlPcProperties(null, null, null, 120000L, new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L));
		GrpcControlBridgeService service = new GrpcControlBridgeService(processor, storeProvider, metricsRecorder, controlPcProperties);
		StreamObserver<SpringMessage> responseObserver = mock(StreamObserver.class);
		StreamObserver<ControlPcMessage> requestObserver = service.openControlChannel(responseObserver);

		requestObserver.onNext(connectMessage("ROBOT-01"));
		requestObserver.onCompleted();

		verify(processor).handleRobotDisconnected("ROBOT-01");
		verify(responseObserver).onCompleted();
	}

	@Test
	@DisplayName("TaskEvent before Connect lazily registers control channel")
	void openControlChannel_taskEventBeforeConnect_lazilyRegistersChannel() {
		ControlPcTaskEventProcessor processor = mock(ControlPcTaskEventProcessor.class);
		ObjectProvider<RobotRuntimeStateStore> storeProvider = mock(ObjectProvider.class);
		ControlPcMetricsRecorder metricsRecorder = mock(ControlPcMetricsRecorder.class);
		ControlPcProperties controlPcProperties = new ControlPcProperties(null, null, null, 120000L, new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L));
		GrpcControlBridgeService service = new GrpcControlBridgeService(processor, storeProvider, metricsRecorder, controlPcProperties);
		StreamObserver<SpringMessage> responseObserver = mock(StreamObserver.class);
		StreamObserver<ControlPcMessage> requestObserver = service.openControlChannel(responseObserver);

		requestObserver.onNext(taskEventMessage("ROBOT-01"));

		assertThat(service.isConnected("ROBOT-01")).isTrue();
		verify(metricsRecorder).recordStreamConnected("ROBOT-01");
		verify(processor).process(org.mockito.ArgumentMatchers.any());
	}

	@Test
	@DisplayName("TaskEvent lazy registration allows submitTask on same stream")
	void openControlChannel_taskEventBeforeConnect_allowsSubmitTask() {
		ControlPcTaskEventProcessor processor = mock(ControlPcTaskEventProcessor.class);
		ObjectProvider<RobotRuntimeStateStore> storeProvider = mock(ObjectProvider.class);
		ControlPcMetricsRecorder metricsRecorder = mock(ControlPcMetricsRecorder.class);
		ControlPcProperties controlPcProperties = new ControlPcProperties(null, null, null, 120000L, new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L));
		GrpcControlBridgeService service = new GrpcControlBridgeService(processor, storeProvider, metricsRecorder, controlPcProperties);
		StreamObserver<SpringMessage> responseObserver = mock(StreamObserver.class);
		StreamObserver<ControlPcMessage> requestObserver = service.openControlChannel(responseObserver);

		requestObserver.onNext(taskEventMessage("ROBOT-01"));
		boolean submitted = service.submitTask(
			"ROBOT-01",
			SubmitTaskRequest.newBuilder().setRobotId("ROBOT-01").setControlRequestId("ctrl-submit").build()
		);

		assertThat(submitted).isTrue();
		ArgumentCaptor<SpringMessage> captor = ArgumentCaptor.forClass(SpringMessage.class);
		verify(responseObserver).onNext(captor.capture());
		assertThat(captor.getValue().hasSubmitTask()).isTrue();
		assertThat(captor.getValue().getSubmitTask().getControlRequestId()).isEqualTo("ctrl-submit");
	}

	@Test
	@DisplayName("TaskEvent lazy registration is cleaned up on stream completion")
	void openControlChannel_taskEventBeforeConnect_disconnectCleansUpRobot() {
		ControlPcTaskEventProcessor processor = mock(ControlPcTaskEventProcessor.class);
		ObjectProvider<RobotRuntimeStateStore> storeProvider = mock(ObjectProvider.class);
		ControlPcMetricsRecorder metricsRecorder = mock(ControlPcMetricsRecorder.class);
		ControlPcProperties controlPcProperties = new ControlPcProperties(null, null, null, 120000L, new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L));
		GrpcControlBridgeService service = new GrpcControlBridgeService(processor, storeProvider, metricsRecorder, controlPcProperties);
		StreamObserver<SpringMessage> responseObserver = mock(StreamObserver.class);
		StreamObserver<ControlPcMessage> requestObserver = service.openControlChannel(responseObserver);

		requestObserver.onNext(taskEventMessage("ROBOT-01"));
		requestObserver.onCompleted();

		assertThat(service.isConnected("ROBOT-01")).isFalse();
		verify(processor).handleRobotDisconnected("ROBOT-01");
		verify(responseObserver).onCompleted();
	}

	private ControlPcMessage connectMessage(String robotId) {
		return ControlPcMessage.newBuilder()
			.setConnect(ConnectMessage.newBuilder().setRobotId(robotId).build())
			.build();
	}

	private ControlPcMessage taskEventMessage(String robotId) {
		return ControlPcMessage.newBuilder()
			.setTaskEvent(ControlTaskEvent.newBuilder()
				.setRobotId(robotId)
				.setTaskStatus("EXECUTING")
				.setTaskType("PICK_AND_DELIVER")
				.setCurrentStep("grasp")
				.setProgressPercent(10.0F)
				.setControlRequestId("ctrl-1")
				.build())
			.build();
	}
}
