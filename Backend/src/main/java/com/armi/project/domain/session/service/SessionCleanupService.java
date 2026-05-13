package com.armi.project.domain.session.service;

import java.time.OffsetDateTime;
import java.util.List;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;

import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.request.service.RequestService;
import com.armi.project.domain.session.config.SessionProperties;
import com.armi.project.domain.session.entity.Session;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Service
@RequiredArgsConstructor
@Slf4j
public class SessionCleanupService {

	private final SessionService sessionService;
	private final ChatMessageService chatMessageService;
	private final RequestService requestService;
	private final MissionService missionService;
	private final NurseCallService nurseCallService;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;
	private final SessionProperties sessionProperties;
	private final SessionMemorySyncService sessionMemorySyncService;

	public int cleanupExpiredSessions() {
		return cleanupExpiredSessions(OffsetDateTime.now());
	}

	int cleanupExpiredSessions(OffsetDateTime now) {
		List<Session> activeSessions = sessionService.findActiveSessions();
		int endedCount = 0;
		for (Session session : activeSessions) {
			if (!shouldEndSession(session, now)) {
				continue;
			}
			Session endedSession = sessionService.endSession(session.getSessionId());
			updateTabletRuntimeState(endedSession);
			requestMemoryExtraction(endedSession);
			endedCount++;
		}
		return endedCount;
	}

	private boolean shouldEndSession(Session session, OffsetDateTime now) {
		if (session == null || session.getEndedAt() != null) {
			return false;
		}
		if (hasBlockingActivity(session)) {
			return false;
		}
		OffsetDateTime lastActivityAt = chatMessageService.findLastActivityAt(session.getSessionId())
			.orElse(session.getStartedAt());
		boolean idleExpired = !lastActivityAt.plus(sessionProperties.idleTimeout()).isAfter(now);
		boolean absoluteExpired = !session.getStartedAt().plus(sessionProperties.absoluteTimeout()).isAfter(now);
		return idleExpired || absoluteExpired;
	}

	private boolean hasBlockingActivity(Session session) {
		return requestService.hasActiveConversationRequest(session.getSessionId())
			|| missionService.findLatestActiveMission(session.getSessionId()).isPresent()
			|| nurseCallService.findLatestActiveNurseCall(session.getPatientId()).isPresent();
	}

	private void updateTabletRuntimeState(Session session) {
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		try {
			TabletRuntimeState current = store.findByTabletId(session.getTabletId()).orElse(null);
			store.update(new UpdateTabletRuntimeStateCommand(
				session.getTabletId(),
				session.getPatientId(),
				session.getBedStationId(),
				current == null ? null : current.robotId(),
				session.getSessionId(),
				null,
				null,
				false,
				false,
				false,
				OffsetDateTime.now()
			));
		} catch (RuntimeException e) {
			log.warn("Redis tablet runtime session cleanup update failed. sessionId={}", session.getSessionId(), e);
		}
	}

	private void requestMemoryExtraction(Session session) {
		try {
			sessionMemorySyncService.requestMemoryExtraction(session);
		} catch (RuntimeException e) {
			log.warn("Session memory extraction request failed. sessionId={}", session.getSessionId(), e);
		}
	}
}
