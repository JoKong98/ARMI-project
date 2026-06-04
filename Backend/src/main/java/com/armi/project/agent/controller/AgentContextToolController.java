package com.armi.project.agent.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.agent.dto.request.AgentContextToolRequest;
import com.armi.project.agent.dto.response.AgentContextToolResponse;
import com.armi.project.agent.facade.AgentContextToolFacade;

import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/internal/api/v1/agent-tools")
public class AgentContextToolController {

	private final AgentContextToolFacade agentContextToolFacade;

	@PostMapping("/context")
	public ResponseEntity<AgentContextToolResponse> getContext(
		@RequestBody AgentContextToolRequest request
	) {
		return ResponseEntity.ok(agentContextToolFacade.getContext(request));
	}
}
