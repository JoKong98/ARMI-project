package com.armi.project.common.fcm;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class FakeFcmClientTest {

	@Test
	@DisplayName("FakeFcmClient는 기본적으로 성공 결과를 반환한다")
	void fakeClientReturnsSuccessByDefault() {
		FakeFcmClient client = new FakeFcmClient();

		FcmSendResult result = client.send(new FcmMessage("token-123", Map.of("nurseCallId", "1")));

		assertThat(result.success()).isTrue();
		assertThat(result.status()).isEqualTo(FcmSendStatus.SUCCESS);
		assertThat(result.providerMessageId()).isEqualTo("fake-message-id");
	}

	@Test
	@DisplayName("FakeFcmClient는 invalid token 시뮬레이션을 지원한다")
	void fakeClientCanSimulateInvalidToken() {
		FakeFcmClient client = new FakeFcmClient(Set.of("invalid-token"), Set.of());

		FcmSendResult result = client.send(new FcmMessage("invalid-token", Map.of("nurseCallId", "1")));

		assertThat(result.invalidToken()).isTrue();
		assertThat(result.failureReason()).isEqualTo(FcmFailureReason.INVALID_TOKEN);
		assertThat(result.providerErrorCode()).isEqualTo("FAKE_INVALID_TOKEN");
	}

	@Test
	@DisplayName("FakeFcmClient는 일반 실패 시뮬레이션을 지원한다")
	void fakeClientCanSimulateFailure() {
		FakeFcmClient client = new FakeFcmClient(Set.of(), Set.of("failure-token"));

		FcmSendResult result = client.send(new FcmMessage("failure-token", Map.of("nurseCallId", "1")));

		assertThat(result.success()).isFalse();
		assertThat(result.status()).isEqualTo(FcmSendStatus.FAILED);
		assertThat(result.providerErrorCode()).isEqualTo("FAKE_SEND_FAILED");
	}

	@Test
	@DisplayName("FcmMessage toString은 token 원문과 data value를 노출하지 않는다")
	void fcmMessageToStringDoesNotExposeTokenOrDataValues() {
		FcmMessage message = new FcmMessage(
			"raw-fcm-token",
			Map.of("requestText", "sensitive request text", "nurseCallId", "1")
		);

		String actual = message.toString();

		assertThat(actual).doesNotContain("raw-fcm-token");
		assertThat(actual).doesNotContain("sensitive request text");
		assertThat(actual).contains("***MASKED***");
		assertThat(actual).contains("requestText");
	}
}
