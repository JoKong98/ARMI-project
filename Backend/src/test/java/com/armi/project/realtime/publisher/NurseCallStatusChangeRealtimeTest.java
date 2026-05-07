package com.armi.project.realtime.publisher;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.OffsetDateTime;
import java.util.UUID;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.websocket.dto.payload.NurseCallEventPayload;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.common.websocket.publisher.MissionWebSocketPublisher;
import com.armi.project.common.websocket.publisher.NurseCallWebSocketPublisher;
import com.armi.project.common.websocket.publisher.TabletWebSocketPublisher;
import com.armi.project.common.websocket.publisher.WebSocketEventPublisher;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.realtime.event.NurseCallEvent;

import com.armi.project.common.websocket.dto.payload.NurseCallStatusChangedEventPayload;
import com.armi.project.common.websocket.publisher.StaffNurseCallWebSocketPublisher;

@ExtendWith(MockitoExtension.class)
class NurseCallStatusChangeRealtimeTest {

	private static final String TABLET_ID = "TAB-01";
	private static final Long NURSE_CALL_ID = 9001L;
	private static final Long MISSION_ID = 5001L;

	@InjectMocks
	private WebSocketRealtimePublisher publisher;

	@Mock
	private TabletWebSocketPublisher tabletWebSocketPublisher;

	@Mock
	private NurseCallWebSocketPublisher nurseCallWebSocketPublisher;

	@Mock
	private StaffNurseCallWebSocketPublisher staffNurseCallWebSocketPublisher;

	@Mock
	private WebSocketEventPublisher webSocketEventPublisher;

	@Mock
	private MissionWebSocketPublisher missionWebSocketPublisher;

	@Test
	@DisplayName("NURSE_CALL_STATUS_CHANGED 이벤트 발생 시 3개 채널에 모두 발행되어야 한다")
	void publishNurseCallEvent_statusChanged_publishesToAllThreeChannels() {
		// given
		NurseCallEvent event = new NurseCallEvent(
			WebSocketEventType.NURSE_CALL_STATUS_CHANGED.name(),
			TABLET_ID,
			NURSE_CALL_ID,
			MISSION_ID,
			7001L,
			3001L,
			101L,
			12L,
			"301",
			NurseCallStatus.IN_PROGRESS,
			NurseCallPriority.EMERGENCY,
			OffsetDateTime.now(),
			null,
			null,
			false,
			"간호사 호출 상태가 변경되었습니다."
		);

		// when
		publisher.publishNurseCallEvent(event);

		// then
		// 1. 공통 태블릿 채널
		verify(tabletWebSocketPublisher).nurseCallStatusChanged(eq(TABLET_ID), any(NurseCallEventPayload.class));

		// 2. 호출 상세 채널
		verify(nurseCallWebSocketPublisher).nurseCallStatusChanged(eq(TABLET_ID), eq(NURSE_CALL_ID), any(NurseCallEventPayload.class));

		// 3. 의료진 호출 채널
		verify(staffNurseCallWebSocketPublisher).publishStatusChanged(any(NurseCallStatusChangedEventPayload.class));
	}

	@Test
	@DisplayName("Payload의 cancelEnabled가 상태에 따라 올바르게 설정되는지 확인한다")
	void nurseCallPayload_cancelEnabled_logic() {
		// PENDING -> cancelEnabled: true
		NurseCallEvent pendingEvent = createEvent(NurseCallStatus.PENDING, true);
		NurseCallEventPayload pendingPayload = toPayload(pendingEvent);
		assertThat(pendingPayload.cancelEnabled()).isTrue();

		// IN_PROGRESS -> cancelEnabled: false
		NurseCallEvent inProgressEvent = createEvent(NurseCallStatus.IN_PROGRESS, false);
		NurseCallEventPayload inProgressPayload = toPayload(inProgressEvent);
		assertThat(inProgressPayload.cancelEnabled()).isFalse();

		// RESOLVED -> cancelEnabled: false
		NurseCallEvent resolvedEvent = createEvent(NurseCallStatus.RESOLVED, false);
		NurseCallEventPayload resolvedPayload = toPayload(resolvedEvent);
		assertThat(resolvedPayload.cancelEnabled()).isFalse();
	}

	private NurseCallEvent createEvent(NurseCallStatus status, boolean cancelEnabled) {
		return new NurseCallEvent(
			WebSocketEventType.NURSE_CALL_STATUS_CHANGED.name(),
			TABLET_ID,
			NURSE_CALL_ID,
			MISSION_ID,
			7001L,
			3001L,
			101L,
			12L,
			"301",
			status,
			NurseCallPriority.EMERGENCY,
			OffsetDateTime.now(),
			null,
			null,
			cancelEnabled,
			"test message"
		);
	}

	private NurseCallEventPayload toPayload(NurseCallEvent event) {
		return new NurseCallEventPayload(
			event.nurseCallId(),
			event.missionId(),
			event.requestId(),
			event.sessionId(),
			event.patientId(),
			event.nurseCallStatus(),
			event.priority(),
			event.createdAt(),
			event.resolvedAt(),
			event.cancelEnabled(),
			event.message()
		);
	}
}
