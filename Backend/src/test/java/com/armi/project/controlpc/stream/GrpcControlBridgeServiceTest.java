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
import com.armi.project.common.runtime.redis.RedisRobotRuntimeStateStore;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.controlpc.config.ControlPcProperties;
import com.armi.project.controlpc.grpc.ConnectMessage;
import com.armi.project.controlpc.grpc.ControlPcMessage;
import com.armi.project.controlpc.grpc.SpringMessage;
import com.armi.project.controlpc.service.ControlPcTaskEventProcessor;

import io.grpc.stub.StreamObserver;

class GrpcControlBridgeServiceTest {

	@Test
	@DisplayName("dev profile registers RobotRuntimeStateStore for GrpcControlBridgeService")
	void context_devProfile_registersRobotRuntimeStateStore() {
		new ApplicationContextRunner()
			.withPropertyValues("spring.profiles.active=dev")
			.withBean(StringRedisTemplate.class, () -> mock(StringRedisTemplate.class))
			.withBean(ObjectMapper.class, ObjectMapper::new)
			.withBean(ControlPcTaskEventProcessor.class, () -> mock(ControlPcTaskEventProcessor.class))
			.withBean(ControlPcMetricsRecorder.class, () -> mock(ControlPcMetricsRecorder.class))
			.withBean(ControlPcProperties.class, () -> new ControlPcProperties(null, null, null, new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L)))
			.withUserConfiguration(RedisRobotRuntimeStateStore.class, GrpcControlBridgeService.class)
			.run(context -> {
				assertThat(context).hasSingleBean(RobotRuntimeStateStore.class);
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
		ControlPcProperties controlPcProperties = new ControlPcProperties(null, null, null, new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L));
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
		ControlPcProperties controlPcProperties = new ControlPcProperties(null, null, null, new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L));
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
		ControlPcProperties controlPcProperties = new ControlPcProperties(null, null, null, new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L));
		GrpcControlBridgeService service = new GrpcControlBridgeService(processor, storeProvider, metricsRecorder, controlPcProperties);
		StreamObserver<SpringMessage> responseObserver = mock(StreamObserver.class);
		StreamObserver<ControlPcMessage> requestObserver = service.openControlChannel(responseObserver);

		requestObserver.onNext(connectMessage("ROBOT-01"));
		requestObserver.onCompleted();

		verify(processor).handleRobotDisconnected("ROBOT-01");
		verify(responseObserver).onCompleted();
	}

	private ControlPcMessage connectMessage(String robotId) {
		return ControlPcMessage.newBuilder()
			.setConnect(ConnectMessage.newBuilder().setRobotId(robotId).build())
			.build();
	}
}
