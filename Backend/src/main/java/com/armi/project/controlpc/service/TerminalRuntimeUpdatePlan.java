package com.armi.project.controlpc.service;

record TerminalRuntimeUpdatePlan(
	RuntimeWriteDecision mission,
	RuntimeWriteDecision robot,
	RuntimeWriteDecision tablet
) {
}
