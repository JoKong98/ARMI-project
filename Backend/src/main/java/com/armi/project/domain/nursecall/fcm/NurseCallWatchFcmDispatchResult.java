package com.armi.project.domain.nursecall.fcm;

public record NurseCallWatchFcmDispatchResult(
	Long nurseCallId,
	Long missionId,
	Long requestId,
	int targetCount,
	int successCount,
	int failureCount,
	int invalidTokenCount,
	boolean skipped
) {
}
