package com.armi.project.common.fcm;

public class DisabledFcmClient implements FcmClient {

	@Override
	public FcmSendResult send(FcmMessage message) {
		return FcmSendResult.skipped(FcmFailureReason.DISABLED, "FCM is disabled.");
	}
}
