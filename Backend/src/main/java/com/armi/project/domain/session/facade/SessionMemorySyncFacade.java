package com.armi.project.domain.session.facade;

import org.springframework.stereotype.Component;

import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionMemorySyncService;
import com.armi.project.domain.session.service.SessionService;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class SessionMemorySyncFacade {

	private final SessionService sessionService;
	private final SessionMemorySyncService sessionMemorySyncService;

	public void syncMemory(Long sessionId) {
		Session session = sessionService.getSession(sessionId);
		sessionMemorySyncService.requestMemoryExtraction(session);
	}
}
