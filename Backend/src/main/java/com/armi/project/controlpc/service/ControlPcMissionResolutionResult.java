package com.armi.project.controlpc.service;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.controlpc.dto.ControlRequestMapEntry;

record ControlPcMissionResolutionResult(
	Long missionId,
	String controlRequestId,
	String robotId,
	Long requestId,
	Long sessionId,
	String tabletId,
	Long patientId,
	Long bedStationId,
	ControlRequestMapEntry mapEntry,
	MissionRuntimeState missionRuntime,
	MissionResolutionSource source
) {

	boolean missionResolved() {
		return missionId != null && missionId != 0L;
	}

	String sourceLogValue() {
		return source.logValue();
	}
}
