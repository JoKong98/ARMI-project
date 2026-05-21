package com.armi.project.domain.nursecall.fcm;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

import java.lang.reflect.Method;
import java.time.OffsetDateTime;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.realtime.event.NurseCallEvent;
import com.armi.project.realtime.event.spring.NurseCallCreatedSpringEvent;

@ExtendWith(MockitoExtension.class)
class NurseCallWatchFcmListenerTest {

	@Mock
	private NurseCallWatchFcmDispatchService dispatchService;

	@Test
	@DisplayName("NurseCallCreatedSpringEvent를 수신하면 nurseCallId로 dispatch를 호출한다")
	void handle_dispatchesWithNurseCallId() {
		NurseCallWatchFcmListener listener = new NurseCallWatchFcmListener(dispatchService);

		listener.handle(new NurseCallCreatedSpringEvent(event(9001L)));

		verify(dispatchService).dispatch(9001L);
	}

	@Test
	@DisplayName("handle method는 AFTER_COMMIT TransactionalEventListener이다")
	void handle_hasAfterCommitTransactionalEventListener() throws NoSuchMethodException {
		Method method = NurseCallWatchFcmListener.class.getDeclaredMethod(
			"handle",
			NurseCallCreatedSpringEvent.class
		);

		TransactionalEventListener annotation = method.getAnnotation(TransactionalEventListener.class);

		assertThat(annotation).isNotNull();
		assertThat(annotation.phase()).isEqualTo(TransactionPhase.AFTER_COMMIT);
	}

	@Test
	@DisplayName("이벤트 payload에서 nurseCallId를 정확히 추출한다")
	void handle_extractsNurseCallIdFromPayload() {
		NurseCallWatchFcmListener listener = new NurseCallWatchFcmListener(dispatchService);

		listener.handle(new NurseCallCreatedSpringEvent(event(12345L)));

		verify(dispatchService).dispatch(12345L);
	}

	@Test
	@DisplayName("dispatchService 예외가 발생해도 listener 밖으로 전파하지 않는다")
	void handle_dispatchExceptionDoesNotPropagate() {
		NurseCallWatchFcmListener listener = new NurseCallWatchFcmListener(dispatchService);
		doThrow(new IllegalStateException("dispatch failed")).when(dispatchService).dispatch(9001L);

		assertThatCode(() -> listener.handle(new NurseCallCreatedSpringEvent(event(9001L))))
			.doesNotThrowAnyException();
	}

	@Test
	@DisplayName("nurseCallId가 없으면 dispatch를 호출하지 않는다")
	void handle_missingNurseCallId_skipsDispatch() {
		NurseCallWatchFcmListener listener = new NurseCallWatchFcmListener(dispatchService);

		listener.handle(new NurseCallCreatedSpringEvent(event(null)));

		verify(dispatchService, never()).dispatch(org.mockito.ArgumentMatchers.any());
	}

	@Test
	@DisplayName("payload가 null이어도 dispatch를 호출하지 않고 종료한다")
	void handle_nullPayload_skipsDispatch() {
		NurseCallWatchFcmListener listener = new NurseCallWatchFcmListener(dispatchService);

		assertThatCode(() -> listener.handle(new NurseCallCreatedSpringEvent(null)))
			.doesNotThrowAnyException();

		verify(dispatchService, never()).dispatch(org.mockito.ArgumentMatchers.any());
	}

	private NurseCallEvent event(Long nurseCallId) {
		return new NurseCallEvent(
			"NURSE_CALL_CREATED",
			"tablet-1",
			nurseCallId,
			8001L,
			7001L,
			6001L,
			5001L,
			4001L,
			"501",
			NurseCallStatus.PENDING,
			NurseCallPriority.EMERGENCY,
			OffsetDateTime.parse("2026-05-17T14:05:00+09:00"),
			null,
			null,
			true,
			"nurse call created"
		);
	}
}
