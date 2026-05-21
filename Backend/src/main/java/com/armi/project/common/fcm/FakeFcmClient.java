package com.armi.project.common.fcm;

import java.util.Set;

public class FakeFcmClient implements FcmClient {

	private final Set<String> invalidTokens;
	private final Set<String> failureTokens;

	public FakeFcmClient() {
		this(Set.of(), Set.of());
	}

	public FakeFcmClient(Set<String> invalidTokens, Set<String> failureTokens) {
		this.invalidTokens = Set.copyOf(invalidTokens);
		this.failureTokens = Set.copyOf(failureTokens);
	}

	@Override
	public FcmSendResult send(FcmMessage message) {
		if (invalidTokens.contains(message.token())) {
			return FcmSendResult.invalidToken("FAKE_INVALID_TOKEN");
		}
		if (failureTokens.contains(message.token())) {
			return FcmSendResult.failure(FcmFailureReason.UNKNOWN, "FAKE_SEND_FAILED", "Fake FCM send failed.");
		}
		return FcmSendResult.success("fake-message-id");
	}
}
