package com.armi.project.domain.session.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.domain.session.facade.SessionMemorySyncFacade;

import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/internal/api/v1/sessions")
public class SessionMemorySyncController {

	private final SessionMemorySyncFacade sessionMemorySyncFacade;

	@PostMapping("/{sessionId}/memory/sync")
	public ResponseEntity<Void> syncMemory(@PathVariable Long sessionId) {
		sessionMemorySyncFacade.syncMemory(sessionId);
		return ResponseEntity.accepted().build();
	}
}
