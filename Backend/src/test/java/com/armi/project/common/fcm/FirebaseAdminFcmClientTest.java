package com.armi.project.common.fcm;

import static org.assertj.core.api.Assertions.assertThat;

import com.google.firebase.messaging.MessagingErrorCode;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class FirebaseAdminFcmClientTest {

	@Test
	@DisplayName("Firebase UNREGISTERED 예외 코드는 invalid token 결과로 매핑한다")
	void unregisteredMapsToInvalidToken() {
		FcmSendResult result = FirebaseAdminFcmClient.toFailureResult(MessagingErrorCode.UNREGISTERED);

		assertThat(result.invalidToken()).isTrue();
		assertThat(result.providerErrorCode()).isEqualTo("UNREGISTERED");
	}

	@Test
	@DisplayName("Firebase INVALID_ARGUMENT 예외 코드는 invalid token 결과로 매핑한다")
	void invalidArgumentMapsToInvalidToken() {
		FcmSendResult result = FirebaseAdminFcmClient.toFailureResult(MessagingErrorCode.INVALID_ARGUMENT);

		assertThat(result.invalidToken()).isTrue();
		assertThat(result.providerErrorCode()).isEqualTo("INVALID_ARGUMENT");
	}

	@Test
	@DisplayName("그 외 Firebase 예외 코드는 일반 실패 결과로 매핑한다")
	void otherErrorCodeMapsToFailure() {
		FcmSendResult result = FirebaseAdminFcmClient.toFailureResult(MessagingErrorCode.INTERNAL);

		assertThat(result.status()).isEqualTo(FcmSendStatus.FAILED);
		assertThat(result.failureReason()).isEqualTo(FcmFailureReason.UNKNOWN);
		assertThat(result.providerErrorCode()).isEqualTo("INTERNAL");
	}
}
