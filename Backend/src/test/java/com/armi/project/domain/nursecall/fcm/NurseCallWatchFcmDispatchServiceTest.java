package com.armi.project.domain.nursecall.fcm;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.fcm.FcmClient;
import com.armi.project.common.fcm.FcmFailureReason;
import com.armi.project.common.fcm.FcmMessage;
import com.armi.project.common.fcm.FcmSendResult;
import com.armi.project.domain.nursecall.dto.projection.NurseCallFcmPayloadProjection;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.repository.NurseCallReadRepository;
import com.armi.project.domain.staff.entity.StaffDeviceToken;
import com.armi.project.domain.staff.entity.StaffDeviceType;
import com.armi.project.domain.staff.repository.StaffDeviceTokenRepository;

@ExtendWith(MockitoExtension.class)
class NurseCallWatchFcmDispatchServiceTest {

	@Mock
	private NurseCallReadRepository nurseCallReadRepository;

	@Mock
	private StaffDeviceTokenRepository staffDeviceTokenRepository;

	@Mock
	private FcmClient fcmClient;

	private final NurseCallFcmPayloadBuilder payloadBuilder = new NurseCallFcmPayloadBuilder();

	@Test
	@DisplayName("active watch token이 없으면 dispatch를 skipped 처리한다")
	void dispatch_noActiveToken_returnsSkipped() {
		NurseCallWatchFcmDispatchService service = createService();
		when(nurseCallReadRepository.findFcmPayloadByNurseCallId(9001L)).thenReturn(Optional.of(projection()));
		when(staffDeviceTokenRepository.findByDeviceTypeAndActiveTrue(StaffDeviceType.GALAXY_WATCH))
			.thenReturn(List.of());

		NurseCallWatchFcmDispatchResult result = service.dispatch(9001L);

		assertThat(result.skipped()).isTrue();
		assertThat(result.targetCount()).isZero();
		assertThat(result.successCount()).isZero();
		assertThat(result.failureCount()).isZero();
		verify(fcmClient, never()).send(any());
	}

	@Test
	@DisplayName("projection이 없으면 FCM 발송 없이 종료한다")
	void dispatch_projectionMissing_returnsSkipped() {
		NurseCallWatchFcmDispatchService service = createService();
		when(nurseCallReadRepository.findFcmPayloadByNurseCallId(9001L)).thenReturn(Optional.empty());

		NurseCallWatchFcmDispatchResult result = service.dispatch(9001L);

		assertThat(result.skipped()).isTrue();
		assertThat(result.nurseCallId()).isEqualTo(9001L);
		assertThat(result.missionId()).isNull();
		assertThat(result.requestId()).isNull();
		verify(staffDeviceTokenRepository, never()).findByDeviceTypeAndActiveTrue(any());
		verify(fcmClient, never()).send(any());
	}

	@Test
	@DisplayName("전체 token 발송 성공이면 completed 결과를 반환한다")
	void dispatch_allSuccess_returnsCompletedCounts() {
		NurseCallWatchFcmDispatchService service = createService();
		when(nurseCallReadRepository.findFcmPayloadByNurseCallId(9001L)).thenReturn(Optional.of(projection()));
		when(staffDeviceTokenRepository.findByDeviceTypeAndActiveTrue(StaffDeviceType.GALAXY_WATCH))
			.thenReturn(List.of(token(10L, "raw-fcm-token-1"), token(11L, "raw-fcm-token-2")));
		when(fcmClient.send(any(FcmMessage.class))).thenReturn(FcmSendResult.success("message-id"));

		NurseCallWatchFcmDispatchResult result = service.dispatch(9001L);

		assertThat(result.skipped()).isFalse();
		assertThat(result.targetCount()).isEqualTo(2);
		assertThat(result.successCount()).isEqualTo(2);
		assertThat(result.failureCount()).isZero();
		assertThat(result.invalidTokenCount()).isZero();
	}

	@Test
	@DisplayName("일부 token 발송 실패이면 partial failed 집계 결과를 반환한다")
	void dispatch_partialFailure_returnsPartialCounts() {
		NurseCallWatchFcmDispatchService service = createService();
		when(nurseCallReadRepository.findFcmPayloadByNurseCallId(9001L)).thenReturn(Optional.of(projection()));
		when(staffDeviceTokenRepository.findByDeviceTypeAndActiveTrue(StaffDeviceType.GALAXY_WATCH))
			.thenReturn(List.of(token(10L, "success-token"), token(11L, "failure-token")));
		when(fcmClient.send(any(FcmMessage.class))).thenAnswer(invocation -> {
			FcmMessage message = invocation.getArgument(0);
			if ("failure-token".equals(message.token())) {
				return FcmSendResult.failure(FcmFailureReason.UNKNOWN, "FAKE_SEND_FAILED", "send failed");
			}
			return FcmSendResult.success("message-id");
		});

		NurseCallWatchFcmDispatchResult result = service.dispatch(9001L);

		assertThat(result.targetCount()).isEqualTo(2);
		assertThat(result.successCount()).isEqualTo(1);
		assertThat(result.failureCount()).isEqualTo(1);
		assertThat(result.invalidTokenCount()).isZero();
		assertThat(result.skipped()).isFalse();
	}

	@Test
	@DisplayName("전체 token 발송 실패이면 failed 집계 결과를 반환한다")
	void dispatch_allFailure_returnsFailedCounts() {
		NurseCallWatchFcmDispatchService service = createService();
		when(nurseCallReadRepository.findFcmPayloadByNurseCallId(9001L)).thenReturn(Optional.of(projection()));
		when(staffDeviceTokenRepository.findByDeviceTypeAndActiveTrue(StaffDeviceType.GALAXY_WATCH))
			.thenReturn(List.of(token(10L, "failure-token-1"), token(11L, "failure-token-2")));
		when(fcmClient.send(any(FcmMessage.class)))
			.thenReturn(FcmSendResult.failure(FcmFailureReason.UNKNOWN, "FAKE_SEND_FAILED", "send failed"));

		NurseCallWatchFcmDispatchResult result = service.dispatch(9001L);

		assertThat(result.targetCount()).isEqualTo(2);
		assertThat(result.successCount()).isZero();
		assertThat(result.failureCount()).isEqualTo(2);
		assertThat(result.invalidTokenCount()).isZero();
		assertThat(result.skipped()).isFalse();
	}

	@Test
	@DisplayName("invalid token 결과이면 token을 inactive 처리한다")
	void dispatch_invalidToken_marksTokenInactive() {
		NurseCallWatchFcmDispatchService service = createService();
		StaffDeviceToken invalidToken = token(10L, "invalid-token");
		when(nurseCallReadRepository.findFcmPayloadByNurseCallId(9001L)).thenReturn(Optional.of(projection()));
		when(staffDeviceTokenRepository.findByDeviceTypeAndActiveTrue(StaffDeviceType.GALAXY_WATCH))
			.thenReturn(List.of(invalidToken));
		when(fcmClient.send(any(FcmMessage.class))).thenReturn(FcmSendResult.invalidToken("FAKE_INVALID_TOKEN"));

		NurseCallWatchFcmDispatchResult result = service.dispatch(9001L);

		assertThat(result.failureCount()).isEqualTo(1);
		assertThat(result.invalidTokenCount()).isEqualTo(1);
		assertThat(invalidToken.isActive()).isFalse();
		verify(staffDeviceTokenRepository).save(invalidToken);
	}

	@Test
	@DisplayName("DisabledFcmClient의 skipped 결과는 failure로 집계하지 않는다")
	void dispatch_fcmSkippedResult_returnsSkippedWithoutFailure() {
		NurseCallWatchFcmDispatchService service = createService();
		when(nurseCallReadRepository.findFcmPayloadByNurseCallId(9001L)).thenReturn(Optional.of(projection()));
		when(staffDeviceTokenRepository.findByDeviceTypeAndActiveTrue(StaffDeviceType.GALAXY_WATCH))
			.thenReturn(List.of(token(10L, "raw-fcm-token")));
		when(fcmClient.send(any(FcmMessage.class)))
			.thenReturn(FcmSendResult.skipped(FcmFailureReason.DISABLED, "FCM is disabled."));

		NurseCallWatchFcmDispatchResult result = service.dispatch(9001L);

		assertThat(result.skipped()).isTrue();
		assertThat(result.targetCount()).isEqualTo(1);
		assertThat(result.successCount()).isZero();
		assertThat(result.failureCount()).isZero();
		assertThat(result.invalidTokenCount()).isZero();
	}

	@Test
	@DisplayName("FcmClient 예외가 발생해도 dispatch 밖으로 전파하지 않는다")
	void dispatch_fcmClientException_doesNotPropagate() {
		NurseCallWatchFcmDispatchService service = createService();
		when(nurseCallReadRepository.findFcmPayloadByNurseCallId(9001L)).thenReturn(Optional.of(projection()));
		when(staffDeviceTokenRepository.findByDeviceTypeAndActiveTrue(StaffDeviceType.GALAXY_WATCH))
			.thenReturn(List.of(token(10L, "raw-fcm-token")));
		when(fcmClient.send(any(FcmMessage.class))).thenThrow(new IllegalStateException("client failure"));

		assertThatCode(() -> service.dispatch(9001L)).doesNotThrowAnyException();

		NurseCallWatchFcmDispatchResult result = service.dispatch(9001L);
		assertThat(result.failureCount()).isEqualTo(1);
	}

	@Test
	@DisplayName("dispatch가 전달하는 payload에는 type 필드가 없다")
	void dispatch_payloadDoesNotContainType() {
		NurseCallWatchFcmDispatchService service = createService();
		when(nurseCallReadRepository.findFcmPayloadByNurseCallId(9001L)).thenReturn(Optional.of(projection()));
		when(staffDeviceTokenRepository.findByDeviceTypeAndActiveTrue(StaffDeviceType.GALAXY_WATCH))
			.thenReturn(List.of(token(10L, "raw-fcm-token")));
		when(fcmClient.send(any(FcmMessage.class))).thenReturn(FcmSendResult.success("message-id"));
		ArgumentCaptor<FcmMessage> messageCaptor = ArgumentCaptor.forClass(FcmMessage.class);

		service.dispatch(9001L);

		verify(fcmClient).send(messageCaptor.capture());
		assertThat(messageCaptor.getValue().data()).doesNotContainKey("type");
		assertThat(messageCaptor.getValue().data().values())
			.allSatisfy(value -> assertThat(value).isInstanceOf(String.class));
	}

	@Test
	@DisplayName("dispatch result와 FcmMessage toString은 민감 원문을 노출하지 않는다")
	void dispatch_resultAndMessageToStringDoNotExposeSensitiveValues() {
		NurseCallWatchFcmDispatchService service = createService();
		when(nurseCallReadRepository.findFcmPayloadByNurseCallId(9001L)).thenReturn(Optional.of(projection()));
		when(staffDeviceTokenRepository.findByDeviceTypeAndActiveTrue(StaffDeviceType.GALAXY_WATCH))
			.thenReturn(List.of(token(10L, "raw-fcm-token")));
		when(fcmClient.send(any(FcmMessage.class))).thenReturn(FcmSendResult.success("message-id"));
		ArgumentCaptor<FcmMessage> messageCaptor = ArgumentCaptor.forClass(FcmMessage.class);

		NurseCallWatchFcmDispatchResult result = service.dispatch(9001L);

		verify(fcmClient).send(messageCaptor.capture());
		assertThat(result.toString())
			.doesNotContain("raw-fcm-token")
			.doesNotContain("화장실 도움이 필요해요")
			.doesNotContain("김수현");
		assertThat(messageCaptor.getValue().toString())
			.doesNotContain("raw-fcm-token")
			.doesNotContain("화장실 도움이 필요해요")
			.doesNotContain("김수현");
	}

	private NurseCallWatchFcmDispatchService createService() {
		return new NurseCallWatchFcmDispatchService(
			nurseCallReadRepository,
			staffDeviceTokenRepository,
			payloadBuilder,
			fcmClient
		);
	}

	private NurseCallFcmPayloadProjection projection() {
		return new NurseCallFcmPayloadProjection(
			9001L,
			8001L,
			7001L,
			6001L,
			"김수현",
			"501",
			"A",
			NurseCallPriority.EMERGENCY,
			OffsetDateTime.parse("2026-05-17T14:05:00+09:00"),
			"화장실 도움이 필요해요"
		);
	}

	private StaffDeviceToken token(Long tokenId, String fcmToken) {
		StaffDeviceToken token = StaffDeviceToken.create(100L + tokenId, StaffDeviceType.GALAXY_WATCH, fcmToken);
		setField(token, "staffDeviceTokenId", tokenId);
		return token;
	}
}
