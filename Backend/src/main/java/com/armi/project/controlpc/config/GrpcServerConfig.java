package com.armi.project.controlpc.config;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

import com.armi.project.controlpc.stream.GrpcControlBridgeService;

import io.grpc.Server;
import io.grpc.ServerBuilder;
import io.grpc.ServerInterceptors;
import lombok.extern.slf4j.Slf4j;

@Configuration
@Profile({"dev", "prod"})
@Slf4j
public class GrpcServerConfig {

	@Value("${app.grpc.server-port:9090}")
	private int grpcServerPort;

	@Bean(destroyMethod = "shutdown")
	public Server grpcServer(
		GrpcControlBridgeService bridgeService,
		ControlPcGrpcAuthServerInterceptor authInterceptor
	) throws IOException {
		Server server = ServerBuilder.forPort(grpcServerPort)
			.addService(ServerInterceptors.intercept(bridgeService, authInterceptor))
			.keepAliveTime(30, TimeUnit.SECONDS)
			.keepAliveTimeout(10, TimeUnit.SECONDS)
			.permitKeepAliveWithoutCalls(true)
			.build()
			.start();
		log.info("gRPC 서버 시작: port={}", grpcServerPort);
		return server;
	}
}
