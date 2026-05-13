package com.armi.project.domain.session.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.exception.SessionErrorCode;
import com.armi.project.domain.session.repository.SessionRepository;

@ExtendWith(MockitoExtension.class)
class SessionServiceImplTest {

	@Mock
	private SessionRepository sessionRepository;

	@InjectMocks
	private SessionServiceImpl sessionService;

	@Test
	@DisplayName("세션 ID 기준으로 세션을 정상 조회한다")
	void getSession_success() {
		Session session = createSession();

		when(sessionRepository.findById(3001L)).thenReturn(Optional.of(session));

		Session result = sessionService.getSession(3001L);

		assertThat(result.getSessionId()).isEqualTo(3001L);
	}

	@Test
	@DisplayName("존재하지 않는 세션 ID이면 SESSION_NOT_FOUND 예외가 발생한다")
	void getSession_notFound() {
		when(sessionRepository.findById(999L)).thenReturn(Optional.empty());

		assertThatThrownBy(() -> sessionService.getSession(999L))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(SessionErrorCode.SESSION_NOT_FOUND));
	}

	@Test
	@DisplayName("활성 세션 목록을 시작 시각 오름차순으로 조회한다")
	void findActiveSessions_success() {
		Session session = createSession();

		when(sessionRepository.findByEndedAtIsNullOrderByStartedAtAsc()).thenReturn(List.of(session));

		List<Session> result = sessionService.findActiveSessions();

		assertThat(result).containsExactly(session);
	}

	@Test
	@DisplayName("활성 세션을 종료한다")
	void endSession_activeSession_success() {
		Session session = createSession();

		when(sessionRepository.findById(3001L)).thenReturn(Optional.of(session));
		when(sessionRepository.save(session)).thenReturn(session);

		Session result = sessionService.endSession(3001L);

		assertThat(result.getEndedAt()).isNotNull();
	}

	@Test
	@DisplayName("이미 종료된 세션은 종료 시각을 유지한다")
	void endSession_alreadyEnded_keepsEndedAt() {
		Session session = createSession();
		OffsetDateTime endedAt = OffsetDateTime.parse("2026-05-13T10:00:00+09:00");
		setField(session, "endedAt", endedAt);

		when(sessionRepository.findById(3001L)).thenReturn(Optional.of(session));
		when(sessionRepository.save(session)).thenReturn(session);

		Session result = sessionService.endSession(3001L);

		assertThat(result.getEndedAt()).isEqualTo(endedAt);
	}

	private Session createSession() {
		Session session = Session.create(101L, "TAB-05", 12L);
		setField(session, "sessionId", 3001L);
		return session;
	}
}
