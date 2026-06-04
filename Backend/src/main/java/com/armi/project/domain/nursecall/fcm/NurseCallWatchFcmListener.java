package com.armi.project.domain.nursecall.fcm;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

import com.armi.project.realtime.event.NurseCallEvent;
import com.armi.project.realtime.event.spring.NurseCallCreatedSpringEvent;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Slf4j
@Component
@RequiredArgsConstructor
public class NurseCallWatchFcmListener {

	private final NurseCallWatchFcmDispatchService dispatchService;

	@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
	public void handle(NurseCallCreatedSpringEvent event) {
		try {
			NurseCallEvent payload = event != null ? event.payload() : null;
			Long nurseCallId = payload != null ? payload.nurseCallId() : null;
			if (nurseCallId == null) {
				log.warn(
					"event=NURSE_CALL_FCM_LISTENER_SKIPPED reason={} eventType={}",
					"NURSE_CALL_ID_MISSING",
					payload != null ? payload.eventType() : null
				);
				return;
			}

			log.debug(
				"event=NURSE_CALL_FCM_LISTENER_RECEIVED nurseCallId={} eventType={}",
				nurseCallId,
				payload.eventType()
			);
			dispatchService.dispatch(nurseCallId);
		} catch (Exception e) {
			log.warn(
				"event=NURSE_CALL_FCM_LISTENER_FAILED reason={} exceptionType={}",
				"DISPATCH_FAILED",
				e.getClass().getSimpleName()
			);
		}
	}
}
