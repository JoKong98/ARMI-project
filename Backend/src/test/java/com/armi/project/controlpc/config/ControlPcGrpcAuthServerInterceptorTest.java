package com.armi.project.controlpc.config;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Duration;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import io.grpc.Metadata;
import io.grpc.ServerCall;
import io.grpc.ServerCallHandler;
import io.grpc.Status;

class ControlPcGrpcAuthServerInterceptorTest {

	@Test
	@DisplayName("auth disabled이면 authorization metadata 없이 통과한다")
	void interceptCall_authDisabled_allowsMissingToken() {
		ControlPcGrpcAuthServerInterceptor interceptor = interceptor(false, "secret-token");
		CallFixture fixture = new CallFixture();

		ServerCall.Listener<String> actual = interceptor.interceptCall(fixture.call, fixture.headers, fixture.next);

		assertThat(actual).isSameAs(fixture.expectedListener);
		verify(fixture.next).startCall(fixture.call, fixture.headers);
		verify(fixture.call, never()).close(any(Status.class), any(Metadata.class));
	}

	@Test
	@DisplayName("auth enabled이고 authorization metadata가 없으면 UNAUTHENTICATED를 반환한다")
	void interceptCall_authEnabledWithoutToken_rejects() {
		ControlPcGrpcAuthServerInterceptor interceptor = interceptor(true, "secret-token");
		CallFixture fixture = new CallFixture();

		interceptor.interceptCall(fixture.call, fixture.headers, fixture.next);

		verifyUnauthenticated(fixture.call);
		verify(fixture.next, never()).startCall(any(), any());
	}

	@Test
	@DisplayName("auth enabled이고 token이 틀리면 UNAUTHENTICATED를 반환한다")
	void interceptCall_authEnabledWithInvalidToken_rejects() {
		ControlPcGrpcAuthServerInterceptor interceptor = interceptor(true, "secret-token");
		CallFixture fixture = new CallFixture();
		Metadata headers = headers("wrong-token");

		interceptor.interceptCall(fixture.call, headers, fixture.next);

		verifyUnauthenticated(fixture.call);
		verify(fixture.next, never()).startCall(any(), any());
	}

	@Test
	@DisplayName("auth enabled이고 token이 일치하면 통과한다")
	void interceptCall_authEnabledWithValidToken_allows() {
		ControlPcGrpcAuthServerInterceptor interceptor = interceptor(true, "secret-token");
		CallFixture fixture = new CallFixture();
		Metadata headers = headers("secret-token");
		when(fixture.next.startCall(fixture.call, headers)).thenReturn(fixture.expectedListener);

		ServerCall.Listener<String> actual = interceptor.interceptCall(fixture.call, headers, fixture.next);

		assertThat(actual).isSameAs(fixture.expectedListener);
		verify(fixture.next).startCall(fixture.call, headers);
		verify(fixture.call, never()).close(any(Status.class), any(Metadata.class));
	}

	@Test
	@DisplayName("auth enabled이고 configured token이 비어 있으면 fail-closed로 UNAUTHENTICATED를 반환한다")
	void interceptCall_authEnabledWithBlankConfiguredToken_rejects() {
		ControlPcGrpcAuthServerInterceptor interceptor = interceptor(true, "");
		CallFixture fixture = new CallFixture();

		interceptor.interceptCall(fixture.call, headers("secret-token"), fixture.next);

		verifyUnauthenticated(fixture.call);
		verify(fixture.next, never()).startCall(any(), any());
	}

	@Test
	@DisplayName("auth 설정이 누락되면 fail-closed로 UNAUTHENTICATED를 반환한다")
	void interceptCall_missingAuthProperties_rejects() {
		ControlPcProperties properties = new ControlPcProperties(
			"127.0.0.1:50051",
			Duration.ofSeconds(3),
			"ROBOT-01",
			120000L,
			null
		);
		ControlPcGrpcAuthServerInterceptor interceptor = new ControlPcGrpcAuthServerInterceptor(properties);
		CallFixture fixture = new CallFixture();

		interceptor.interceptCall(fixture.call, headers("secret-token"), fixture.next);

		verifyUnauthenticated(fixture.call);
		verify(fixture.next, never()).startCall(any(), any());
	}

	private ControlPcGrpcAuthServerInterceptor interceptor(boolean enabled, String token) {
		ControlPcProperties properties = new ControlPcProperties(
			"127.0.0.1:50051",
			Duration.ofSeconds(3),
			"ROBOT-01",
			120000L,
			new ControlPcProperties.Grpc(new ControlPcProperties.Auth(enabled, token), 0L)
		);
		return new ControlPcGrpcAuthServerInterceptor(properties);
	}

	private Metadata headers(String token) {
		Metadata headers = new Metadata();
		headers.put(ControlPcGrpcAuthServerInterceptor.AUTHORIZATION_KEY, "Bearer " + token);
		return headers;
	}

	private void verifyUnauthenticated(ServerCall<String, String> call) {
		verify(call).close(
			argThat(status -> status.getCode() == Status.Code.UNAUTHENTICATED),
			any(Metadata.class)
		);
	}

	private static final class CallFixture {
		private final Metadata headers = new Metadata();
		private final ServerCall.Listener<String> expectedListener = new ServerCall.Listener<>() {
		};
		private final ServerCall<String, String> call = mockServerCall();
		private final ServerCallHandler<String, String> next = mockServerCallHandler();

		private CallFixture() {
			when(next.startCall(call, headers)).thenReturn(expectedListener);
		}

		@SuppressWarnings("unchecked")
		private static ServerCall<String, String> mockServerCall() {
			return mock(ServerCall.class);
		}

		@SuppressWarnings("unchecked")
		private static ServerCallHandler<String, String> mockServerCallHandler() {
			return mock(ServerCallHandler.class);
		}
	}
}
