package com.armi.project.controlpc.service;

import java.util.Optional;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.controlpc.dto.ControlPcTaskEvent;
import com.armi.project.controlpc.dto.ControlRequestMapEntry;
import com.armi.project.controlpc.store.ControlRequestMapStore;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class ControlPcMissionContextResolver {

	private final ObjectProvider<ControlRequestMapStore> controlRequestMapStoreProvider;
	private final ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	ControlPcMissionResolutionResult resolve(ControlPcTaskEvent event) {
		ControlRequestMapEntry mapEntry = null;
		Long missionId = event.missionId();
		MissionResolutionSource source = MissionResolutionSource.EVENT_MISSION_ID;

		if (missionId == null || missionId == 0L) {
			if (!StringUtils.hasText(event.controlRequestId())) {
				return result(event, null, null, null, MissionResolutionSource.BLANK_CONTROL_REQUEST_ID);
			}
			ControlRequestMapStore store = controlRequestMapStoreProvider.getIfAvailable();
			if (store == null) {
				return result(event, null, null, null, MissionResolutionSource.STORE_UNAVAILABLE);
			}
			mapEntry = store.findByControlRequestId(event.controlRequestId()).orElse(null);
			if (mapEntry == null) {
				return result(event, null, null, null, MissionResolutionSource.MAP_MISS);
			}
			missionId = mapEntry.missionId();
			source = MissionResolutionSource.CONTROL_REQUEST_MAP;
		} else {
			mapEntry = lookupControlRequestMap(event.controlRequestId());
		}

		MissionRuntimeState missionRuntime = findMissionRuntime(missionId);
		return result(event, missionId, mapEntry, missionRuntime, source);
	}

	private ControlRequestMapEntry lookupControlRequestMap(String controlRequestId) {
		if (!StringUtils.hasText(controlRequestId)) {
			return null;
		}
		ControlRequestMapStore store = controlRequestMapStoreProvider.getIfAvailable();
		if (store == null) {
			return null;
		}
		return store.findByControlRequestId(controlRequestId).orElse(null);
	}

	private MissionRuntimeState findMissionRuntime(Long missionId) {
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null || missionId == null) {
			return null;
		}
		Optional<MissionRuntimeState> current = store.findByMissionId(missionId);
		return current != null ? current.orElse(null) : null;
	}

	private ControlPcMissionResolutionResult result(
		ControlPcTaskEvent event,
		Long missionId,
		ControlRequestMapEntry mapEntry,
		MissionRuntimeState missionRuntime,
		MissionResolutionSource source
	) {
		return new ControlPcMissionResolutionResult(
			missionId,
			event.controlRequestId(),
			valueFrom(event.robotId(), valueFrom(mapEntry != null ? mapEntry.robotId() : null,
				missionRuntime != null ? missionRuntime.robotId() : null)),
			valueFrom(mapEntry != null ? mapEntry.requestId() : null, missionRuntime != null ? missionRuntime.requestId() : null),
			valueFrom(mapEntry != null ? mapEntry.sessionId() : null, missionRuntime != null ? missionRuntime.sessionId() : null),
			valueFrom(mapEntry != null ? mapEntry.tabletId() : null, missionRuntime != null ? missionRuntime.tabletId() : null),
			valueFrom(mapEntry != null ? mapEntry.patientId() : null, missionRuntime != null ? missionRuntime.patientId() : null),
			valueFrom(mapEntry != null ? mapEntry.bedStationId() : null,
				missionRuntime != null ? missionRuntime.bedStationId() : null),
			mapEntry,
			missionRuntime,
			source
		);
	}

	private <T> T valueFrom(T primary, T fallback) {
		return primary != null ? primary : fallback;
	}
}
