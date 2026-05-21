package com.armi.project.domain.nursecall.fcm;

import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Service;

import com.armi.project.common.fcm.FcmClient;
import com.armi.project.common.fcm.FcmFailureReason;
import com.armi.project.common.fcm.FcmMessage;
import com.armi.project.common.fcm.FcmSendResult;
import com.armi.project.domain.nursecall.dto.projection.NurseCallFcmPayloadProjection;
import com.armi.project.domain.nursecall.repository.NurseCallReadRepository;
import com.armi.project.domain.staff.entity.StaffDeviceToken;
import com.armi.project.domain.staff.entity.StaffDeviceType;
import com.armi.project.domain.staff.repository.StaffDeviceTokenRepository;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Slf4j
@Service
@RequiredArgsConstructor
public class NurseCallWatchFcmDispatchService {

	private final NurseCallReadRepository nurseCallReadRepository;
	private final StaffDeviceTokenRepository staffDeviceTokenRepository;
	private final NurseCallFcmPayloadBuilder payloadBuilder;
	private final FcmClient fcmClient;

	public NurseCallWatchFcmDispatchResult dispatch(Long nurseCallId) {
		try {
			return dispatchSafely(nurseCallId);
		} catch (Exception e) {
			log.error(
				"event=FCM_CONFIGURATION_ERROR nurseCallId={} reason={} exceptionType={}",
				nurseCallId,
				"UNEXPECTED_DISPATCH_EXCEPTION",
				e.getClass().getSimpleName()
			);
			return new NurseCallWatchFcmDispatchResult(nurseCallId, null, null, 0, 0, 0, 0, true);
		}
	}

	private NurseCallWatchFcmDispatchResult dispatchSafely(Long nurseCallId) {
		NurseCallFcmPayloadProjection projection = nurseCallReadRepository.findFcmPayloadByNurseCallId(nurseCallId)
			.orElse(null);
		if (projection == null) {
			log.warn(
				"event=NURSE_CALL_FCM_DISPATCH_SKIPPED nurseCallId={} reason={}",
				nurseCallId,
				"PAYLOAD_NOT_FOUND"
			);
			return new NurseCallWatchFcmDispatchResult(nurseCallId, null, null, 0, 0, 0, 0, true);
		}

		List<StaffDeviceToken> targets = staffDeviceTokenRepository.findByDeviceTypeAndActiveTrue(
			StaffDeviceType.GALAXY_WATCH
		);
		int targetCount = targets.size();
		log.info(
			"event=NURSE_CALL_FCM_DISPATCH_STARTED nurseCallId={} missionId={} requestId={} targetCount={} deviceType={}",
			projection.nurseCallId(),
			projection.missionId(),
			projection.requestId(),
			targetCount,
			StaffDeviceType.GALAXY_WATCH
		);

		if (targets.isEmpty()) {
			log.info(
				"event=NURSE_CALL_FCM_DISPATCH_SKIPPED nurseCallId={} missionId={} requestId={} reason={}",
				projection.nurseCallId(),
				projection.missionId(),
				projection.requestId(),
				"NO_ACTIVE_WATCH_TOKEN"
			);
			return toResult(projection, targetCount, 0, 0, 0, true);
		}

		Map<String, String> data;
		try {
			data = payloadBuilder.build(projection);
		} catch (Exception e) {
			log.error(
				"event=NURSE_CALL_FCM_DISPATCH_FAILED nurseCallId={} missionId={} requestId={} targetCount={} successCount=0 failureCount={} reason={} exceptionType={}",
				projection.nurseCallId(),
				projection.missionId(),
				projection.requestId(),
				targetCount,
				targetCount,
				"PAYLOAD_BUILD_FAILED",
				e.getClass().getSimpleName()
			);
			return toResult(projection, targetCount, 0, targetCount, 0, false);
		}

		DispatchCounts counts = sendAll(projection, targets, data);
		logDispatchCompleted(projection, targetCount, counts);
		return toResult(
			projection,
			targetCount,
			counts.successCount(),
			counts.failureCount(),
			counts.invalidTokenCount(),
			counts.skippedCount() > 0 && counts.successCount() == 0 && counts.failureCount() == 0
		);
	}

	private DispatchCounts sendAll(
		NurseCallFcmPayloadProjection projection,
		List<StaffDeviceToken> targets,
		Map<String, String> data
	) {
		DispatchCounts counts = new DispatchCounts();
		for (StaffDeviceToken target : targets) {
			FcmSendResult result = sendToTarget(projection, target, data);
			if (result.success()) {
				counts.successCount++;
				continue;
			}
			if (result.skipped()) {
				counts.skippedCount++;
				continue;
			}
			counts.failureCount++;
			if (result.invalidToken()) {
				counts.invalidTokenCount++;
				markInvalidToken(target, result);
			}
			if (result.failureReason() == FcmFailureReason.CONFIGURATION_ERROR) {
				log.error(
					"event=FCM_CONFIGURATION_ERROR nurseCallId={} missionId={} requestId={} reason={} providerErrorCode={} message={}",
					projection.nurseCallId(),
					projection.missionId(),
					projection.requestId(),
					result.failureReason(),
					result.providerErrorCode(),
					sanitize(result.sanitizedMessage())
				);
			}
		}
		return counts;
	}

	private FcmSendResult sendToTarget(
		NurseCallFcmPayloadProjection projection,
		StaffDeviceToken target,
		Map<String, String> data
	) {
		try {
			return fcmClient.send(new FcmMessage(target.getFcmToken(), data));
		} catch (Exception e) {
			log.error(
				"event=FCM_CONFIGURATION_ERROR nurseCallId={} missionId={} requestId={} tokenId={} reason={} exceptionType={}",
				projection.nurseCallId(),
				projection.missionId(),
				projection.requestId(),
				target.getStaffDeviceTokenId(),
				"FCM_CLIENT_EXCEPTION",
				e.getClass().getSimpleName()
			);
			return FcmSendResult.failure(
				FcmFailureReason.CONFIGURATION_ERROR,
				"FCM_CLIENT_EXCEPTION",
				"FCM client send failed."
			);
		}
	}

	private void markInvalidToken(StaffDeviceToken target, FcmSendResult result) {
		target.markInactive();
		staffDeviceTokenRepository.save(target);
		log.warn(
			"event=WATCH_TOKEN_INVALID staffDeviceTokenId={} staffId={} deviceType={} action={} reason={} providerErrorCode={}",
			target.getStaffDeviceTokenId(),
			target.getStaffId(),
			target.getDeviceType(),
			"MARK_INACTIVE",
			result.failureReason(),
			result.providerErrorCode()
		);
	}

	private void logDispatchCompleted(
		NurseCallFcmPayloadProjection projection,
		int targetCount,
		DispatchCounts counts
	) {
		if (counts.skippedCount() > 0 && counts.successCount() == 0 && counts.failureCount() == 0) {
			log.info(
				"event=NURSE_CALL_FCM_DISPATCH_SKIPPED nurseCallId={} missionId={} requestId={} targetCount={} reason={}",
				projection.nurseCallId(),
				projection.missionId(),
				projection.requestId(),
				targetCount,
				"FCM_SEND_SKIPPED"
			);
			return;
		}
		if (counts.failureCount() == 0) {
			log.info(
				"event=NURSE_CALL_FCM_DISPATCH_COMPLETED nurseCallId={} missionId={} requestId={} targetCount={} successCount={} failureCount=0 invalidTokenCount={}",
				projection.nurseCallId(),
				projection.missionId(),
				projection.requestId(),
				targetCount,
				counts.successCount(),
				counts.invalidTokenCount()
			);
			return;
		}
		if (counts.successCount() > 0) {
			log.warn(
				"event=NURSE_CALL_FCM_DISPATCH_PARTIAL_FAILED nurseCallId={} missionId={} requestId={} targetCount={} successCount={} failureCount={} invalidTokenCount={}",
				projection.nurseCallId(),
				projection.missionId(),
				projection.requestId(),
				targetCount,
				counts.successCount(),
				counts.failureCount(),
				counts.invalidTokenCount()
			);
			return;
		}
		log.warn(
			"event=NURSE_CALL_FCM_DISPATCH_FAILED nurseCallId={} missionId={} requestId={} targetCount={} successCount=0 failureCount={} invalidTokenCount={} reason={}",
			projection.nurseCallId(),
			projection.missionId(),
			projection.requestId(),
			targetCount,
			counts.failureCount(),
			counts.invalidTokenCount(),
			"ALL_SEND_FAILED"
		);
	}

	private NurseCallWatchFcmDispatchResult toResult(
		NurseCallFcmPayloadProjection projection,
		int targetCount,
		int successCount,
		int failureCount,
		int invalidTokenCount,
		boolean skipped
	) {
		return new NurseCallWatchFcmDispatchResult(
			projection.nurseCallId(),
			projection.missionId(),
			projection.requestId(),
			targetCount,
			successCount,
			failureCount,
			invalidTokenCount,
			skipped
		);
	}

	private String sanitize(String message) {
		if (message == null || message.isBlank()) {
			return "";
		}
		return message.replaceAll("[\\r\\n\\t]", " ");
	}

	private static class DispatchCounts {

		private int successCount;
		private int failureCount;
		private int invalidTokenCount;
		private int skippedCount;

		private int successCount() {
			return successCount;
		}

		private int failureCount() {
			return failureCount;
		}

		private int invalidTokenCount() {
			return invalidTokenCount;
		}

		private int skippedCount() {
			return skippedCount;
		}
	}
}
