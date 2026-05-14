package com.armi.project.domain.session.service;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
@ConditionalOnProperty(prefix = "app.session", name = "cleanup-enabled", havingValue = "true", matchIfMissing = true)
public class SessionCleanupScheduler {

	private final SessionCleanupService sessionCleanupService;

	@Scheduled(fixedDelayString = "${app.session.cleanup-interval:5m}")
	public void cleanupExpiredSessions() {
		sessionCleanupService.cleanupExpiredSessions();
	}
}
