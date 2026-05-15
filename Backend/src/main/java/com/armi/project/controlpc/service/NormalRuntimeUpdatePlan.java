package com.armi.project.controlpc.service;

record NormalRuntimeUpdatePlan(
	RuntimeWriteDecision mission,
	RuntimeWriteDecision robot
) {
}
