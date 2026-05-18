package com.armi.project.common.fcm;

import com.google.firebase.messaging.AndroidConfig;
import com.google.firebase.messaging.FirebaseMessaging;
import com.google.firebase.messaging.FirebaseMessagingException;
import com.google.firebase.messaging.Message;
import com.google.firebase.messaging.MessagingErrorCode;

public class FirebaseAdminFcmClient implements FcmClient {

	private final FirebaseMessaging firebaseMessaging;

	public FirebaseAdminFcmClient(FirebaseMessaging firebaseMessaging) {
		this.firebaseMessaging = firebaseMessaging;
	}

	@Override
	public FcmSendResult send(FcmMessage message) {
		Message firebaseMessage = Message.builder()
			.setToken(message.token())
			.putAllData(message.data())
			.setAndroidConfig(AndroidConfig.builder()
				.setPriority(AndroidConfig.Priority.HIGH)
				.build())
			.build();
		try {
			return FcmSendResult.success(firebaseMessaging.send(firebaseMessage));
		} catch (FirebaseMessagingException e) {
			return mapException(e);
		}
	}

	FcmSendResult mapException(FirebaseMessagingException exception) {
		MessagingErrorCode messagingErrorCode = exception.getMessagingErrorCode();
		return toFailureResult(messagingErrorCode);
	}

	static FcmSendResult toFailureResult(MessagingErrorCode messagingErrorCode) {
		String providerErrorCode = messagingErrorCode != null ? messagingErrorCode.name() : "UNKNOWN";
		if (messagingErrorCode == MessagingErrorCode.UNREGISTERED
			|| messagingErrorCode == MessagingErrorCode.INVALID_ARGUMENT) {
			return FcmSendResult.invalidToken(providerErrorCode);
		}
		return FcmSendResult.failure(
			FcmFailureReason.UNKNOWN,
			providerErrorCode,
			"Firebase messaging send failed."
		);
	}
}
