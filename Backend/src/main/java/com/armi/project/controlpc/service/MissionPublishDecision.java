package com.armi.project.controlpc.service;

public record MissionPublishDecision(
	boolean publish,
	PublishDecisionReason reason,
	boolean terminal,
	boolean bypassThrottle
) {
}
