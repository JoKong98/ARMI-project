package com.armi.project.common.fcm;

public record FcmSendResult(
	FcmSendStatus status,
	FcmFailureReason failureReason,
	String providerMessageId,
	String providerErrorCode,
	String sanitizedMessage
) {

	public static FcmSendResult success(String providerMessageId) {
		return new FcmSendResult(FcmSendStatus.SUCCESS, null, providerMessageId, null, null);
	}

	public static FcmSendResult skipped(FcmFailureReason reason, String sanitizedMessage) {
		return new FcmSendResult(FcmSendStatus.SKIPPED, reason, null, null, sanitizedMessage);
	}

	public static FcmSendResult invalidToken(String providerErrorCode) {
		return new FcmSendResult(
			FcmSendStatus.INVALID_TOKEN,
			FcmFailureReason.INVALID_TOKEN,
			null,
			providerErrorCode,
			"FCM token is invalid or unregistered."
		);
	}

	public static FcmSendResult failure(FcmFailureReason reason, String providerErrorCode, String sanitizedMessage) {
		return new FcmSendResult(FcmSendStatus.FAILED, reason, null, providerErrorCode, sanitizedMessage);
	}

	public boolean success() {
		return status == FcmSendStatus.SUCCESS;
	}

	public boolean invalidToken() {
		return status == FcmSendStatus.INVALID_TOKEN;
	}

	public boolean skipped() {
		return status == FcmSendStatus.SKIPPED;
	}
}
