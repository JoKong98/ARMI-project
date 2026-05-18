package com.armi.project.common.fcm;

public interface FcmClient {

	FcmSendResult send(FcmMessage message);
}
