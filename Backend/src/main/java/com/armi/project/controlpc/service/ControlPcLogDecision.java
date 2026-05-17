package com.armi.project.controlpc.service;

record ControlPcLogDecision(
	LogScope scope,
	LogDecisionLevel level,
	boolean log,
	boolean throttled,
	boolean warningHandled,
	ControlPcLogThrottleKey key
) {

	static ControlPcLogDecision suppressed(LogScope scope, ControlPcLogThrottleKey key) {
		return new ControlPcLogDecision(scope, LogDecisionLevel.SUPPRESSED, false, true, true, key);
	}
}
