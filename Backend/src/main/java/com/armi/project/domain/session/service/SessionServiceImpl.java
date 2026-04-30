package com.armi.project.domain.session.service;

import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.repository.SessionRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class SessionServiceImpl implements SessionService {

	private final SessionRepository sessionRepository;

	@Override
	@Transactional(readOnly = true)
	public boolean hasActiveSession(String tabletId) {
		return sessionRepository.existsByTabletIdAndEndedAtIsNull(tabletId);
	}

	@Override
	@Transactional(readOnly = true)
	public Optional<Session> findActiveSession(String tabletId) {
		return sessionRepository.findTopByTabletIdAndEndedAtIsNullOrderByStartedAtDesc(tabletId);
	}

	@Override
	@Transactional
	public Session getOrCreateSession(Long patientId, String tabletId, Long bedStationId) {
		return sessionRepository
			.findTopByTabletIdAndEndedAtIsNullOrderByStartedAtDesc(tabletId)
			.orElseGet(() -> sessionRepository.save(
				Session.create(patientId, tabletId, bedStationId)
			));
	}
}
