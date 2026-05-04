package com.armi.project.agent.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.agent.dto.request.AgentObjectPolicyToolRequest;
import com.armi.project.agent.dto.response.AgentObjectPolicyToolResponse;
import com.armi.project.agent.service.AgentObjectPolicyToolService;

import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/internal/api/v1/agent-tools")
public class AgentObjectPolicyToolController {

	private final AgentObjectPolicyToolService agentObjectPolicyToolService;

	@PostMapping("/object-policy")
	public ResponseEntity<AgentObjectPolicyToolResponse> getObjectPolicy(
		@RequestBody AgentObjectPolicyToolRequest request
	) {
		return ResponseEntity.ok(agentObjectPolicyToolService.getObjectPolicy(request));
	}
}
