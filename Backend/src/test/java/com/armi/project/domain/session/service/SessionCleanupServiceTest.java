package com.armi.project.domain.session.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;

import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.request.service.RequestService;
import com.armi.project.domain.session.config.SessionProperties;
import com.armi.project.domain.session.entity.Session;

@ExtendWith(MockitoExtension.class)
class SessionCleanupServiceTest {

	@Mock
	private SessionService sessionService;

	@Mock
	private ChatMessageService chatMessageService;

	@Mock
	private RequestService requestService;

	@Mock
	private MissionService missionService;

	@Mock
	private NurseCallService nurseCallService;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

	@Mock
	private SessionMemorySyncService sessionMemorySyncService;

	private SessionCleanupService sessionCleanupService;

	private final SessionProperties sessionProperties = new SessionProperties(
		Duration.ofMinutes(15),
		Duration.ofHours(12),
		Duration.ofMinutes(5),
		true
	);

	@BeforeEach
	void setUp() {
		sessionCleanupService = new SessionCleanupService(
			sessionService,
			chatMessageService,
			requestService,
			missionService,
			nurseCallService,
			tabletRuntimeStateStoreProvider,
			sessionProperties,
			sessionMemorySyncService
		);
	}

	@Test
	@DisplayName("마지막 활동 후 15분이 지난 세션을 종료하고 태블릿 런타임을 갱신한다")
	void cleanupExpiredSessions_idleExpired_endsSessionAndUpdatesRuntime() {
		OffsetDateTime now = OffsetDateTime.parse("2026-05-13T10:30:00+09:00");
		Session session = createSession(now.minusHours(1));
		TabletRuntimeState currentState = new TabletRuntimeState(
			"TAB-05",
			101L,
			12L,
			"ROBOT-01",
			3001L,
			null,
			null,
			true,
			false,
			false,
			now.minusMinutes(20)
		);

		when(sessionService.findActiveSessions()).thenReturn(List.of(session));
		when(requestService.hasActiveConversationRequest(3001L)).thenReturn(false);
		when(missionService.findLatestActiveMission(3001L)).thenReturn(Optional.empty());
		when(nurseCallService.findLatestActiveNurseCall(101L)).thenReturn(Optional.empty());
		when(chatMessageService.findLastActivityAt(3001L)).thenReturn(Optional.of(now.minusMinutes(16)));
		when(sessionService.endSession(3001L)).thenReturn(session);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.of(currentState));

		int endedCount = sessionCleanupService.cleanupExpiredSessions(now);

		assertThat(endedCount).isEqualTo(1);
		ArgumentCaptor<UpdateTabletRuntimeStateCommand> captor =
			ArgumentCaptor.forClass(UpdateTabletRuntimeStateCommand.class);
		verify(tabletRuntimeStateStore).update(captor.capture());
		assertThat(captor.getValue().tabletId()).isEqualTo("TAB-05");
		assertThat(captor.getValue().hasActiveSession()).isFalse();
		assertThat(captor.getValue().hasActiveMission()).isFalse();
		assertThat(captor.getValue().hasActiveNurseCall()).isFalse();
		assertThat(captor.getValue().robotId()).isEqualTo("ROBOT-01");
		verify(sessionMemorySyncService).requestMemoryExtraction(session);
	}

	@Test
	@DisplayName("진행 중 요청이 있으면 만료된 세션도 종료하지 않는다")
	void cleanupExpiredSessions_activeRequest_skipsSession() {
		OffsetDateTime now = OffsetDateTime.parse("2026-05-13T10:30:00+09:00");
		Session session = createSession(now.minusHours(1));

		when(sessionService.findActiveSessions()).thenReturn(List.of(session));
		when(requestService.hasActiveConversationRequest(3001L)).thenReturn(true);

		int endedCount = sessionCleanupService.cleanupExpiredSessions(now);

		assertThat(endedCount).isZero();
		verify(sessionService, never()).endSession(any());
		verify(tabletRuntimeStateStore, never()).update(any());
		verify(sessionMemorySyncService, never()).requestMemoryExtraction(any());
	}

	@Test
	@DisplayName("세션 시작 후 12시간이 지나면 최근 활동이 있어도 종료한다")
	void cleanupExpiredSessions_absoluteExpired_endsSession() {
		OffsetDateTime now = OffsetDateTime.parse("2026-05-13T22:30:00+09:00");
		Session session = createSession(now.minusHours(13));

		when(sessionService.findActiveSessions()).thenReturn(List.of(session));
		when(requestService.hasActiveConversationRequest(3001L)).thenReturn(false);
		when(missionService.findLatestActiveMission(3001L)).thenReturn(Optional.empty());
		when(nurseCallService.findLatestActiveNurseCall(101L)).thenReturn(Optional.empty());
		when(chatMessageService.findLastActivityAt(3001L)).thenReturn(Optional.of(now.minusMinutes(1)));
		when(sessionService.endSession(3001L)).thenReturn(session);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(null);

		int endedCount = sessionCleanupService.cleanupExpiredSessions(now);

		assertThat(endedCount).isEqualTo(1);
		verify(sessionService).endSession(3001L);
		verify(sessionMemorySyncService).requestMemoryExtraction(session);
	}

	private Session createSession(OffsetDateTime startedAt) {
		Session session = Session.create(101L, "TAB-05", 12L);
		setField(session, "sessionId", 3001L);
		setField(session, "startedAt", startedAt);
		return session;
	}
}
