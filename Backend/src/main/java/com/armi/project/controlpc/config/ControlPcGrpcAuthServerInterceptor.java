package com.armi.project.controlpc.config;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import io.grpc.Metadata;
import io.grpc.ServerCall;
import io.grpc.ServerCallHandler;
import io.grpc.ServerInterceptor;
import io.grpc.Status;
import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class ControlPcGrpcAuthServerInterceptor implements ServerInterceptor {

	static final Metadata.Key<String> AUTHORIZATION_KEY = Metadata.Key.of(
		"authorization",
		Metadata.ASCII_STRING_MARSHALLER
	);

	private static final String BEARER_PREFIX = "Bearer ";

	private final ControlPcProperties controlPcProperties;

	@Override
	public <ReqT, RespT> ServerCall.Listener<ReqT> interceptCall(
		ServerCall<ReqT, RespT> call,
		Metadata headers,
		ServerCallHandler<ReqT, RespT> next
	) {
		ControlPcProperties.Auth auth = authProperties();
		if (auth != null && !auth.enabled()) {
			return next.startCall(call, headers);
		}

		String configuredToken = auth != null ? auth.token() : null;
		String authorization = headers.get(AUTHORIZATION_KEY);
		if (!isValidBearerToken(authorization, configuredToken)) {
			call.close(Status.UNAUTHENTICATED.withDescription("Invalid gRPC authorization"), new Metadata());
			return new ServerCall.Listener<>() {
			};
		}

		return next.startCall(call, headers);
	}

	private ControlPcProperties.Auth authProperties() {
		ControlPcProperties.Grpc grpc = controlPcProperties.grpc();
		return grpc != null ? grpc.auth() : null;
	}

	private boolean isValidBearerToken(String authorization, String configuredToken) {
		if (!StringUtils.hasText(configuredToken)) {
			return false;
		}
		if (!StringUtils.hasText(authorization) || !authorization.startsWith(BEARER_PREFIX)) {
			return false;
		}
		String actualToken = authorization.substring(BEARER_PREFIX.length());
		return MessageDigest.isEqual(
			actualToken.getBytes(StandardCharsets.UTF_8),
			configuredToken.getBytes(StandardCharsets.UTF_8)
		);
	}
}
