package com.armi.project.realtime.listener;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

import com.armi.project.realtime.event.spring.MissionCanceledSpringEvent;
import com.armi.project.realtime.event.spring.NurseCallCreatedSpringEvent;
import com.armi.project.realtime.publisher.RealtimePublisher;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Slf4j
@Component
@RequiredArgsConstructor
public class RealtimeEventBridge {

	private final RealtimePublisher realtimePublisher;

	@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
	public void onNurseCallCreated(NurseCallCreatedSpringEvent event) {
		try {
			realtimePublisher.publishNurseCallEvent(event.payload());
		} catch (RuntimeException e) {
			log.warn("NurseCall 생성 이벤트 발행 실패. nurseCallId={}", event.payload().nurseCallId(), e);
		}
	}

	@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
	public void onMissionCanceled(MissionCanceledSpringEvent event) {
		try {
			realtimePublisher.publishToMission(event.missionId(), event.missionEvent());
			realtimePublisher.publishToTablet(event.tabletId(), event.tabletEvent());
		} catch (RuntimeException e) {
			log.warn("Mission 취소 이벤트 발행 실패. missionId={}", event.missionId(), e);
		}
	}
}
