package com.armi.project.common.fcm;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class DisabledFcmClientTest {

	@Test
	@DisplayName("DisabledFcmClient는 Firebase 초기화 없이 skip 결과를 반환한다")
	void disabledClientReturnsSkippedResult() {
		DisabledFcmClient client = new DisabledFcmClient();

		FcmSendResult result = client.send(new FcmMessage("token-123", Map.of("nurseCallId", "1")));

		assertThat(result.skipped()).isTrue();
		assertThat(result.failureReason()).isEqualTo(FcmFailureReason.DISABLED);
		assertThat(result.sanitizedMessage()).isEqualTo("FCM is disabled.");
	}
}
