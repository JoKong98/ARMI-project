package com.armi.project.controlpc.service;

record RuntimeWriteDecision(
	RuntimeWriteTarget target,
	boolean write,
	Object command,
	RuntimeSkipReason reason
) {

	static RuntimeWriteDecision write(RuntimeWriteTarget target, Object command) {
		return new RuntimeWriteDecision(target, true, command, RuntimeSkipReason.WRITE_REQUIRED);
	}

	static RuntimeWriteDecision skip(RuntimeWriteTarget target, RuntimeSkipReason reason) {
		return new RuntimeWriteDecision(target, false, null, reason);
	}
}
