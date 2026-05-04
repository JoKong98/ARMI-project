package com.armi.project.domain.tablet.converter;

import org.springframework.stereotype.Component;

import com.armi.project.domain.tablet.dto.response.TabletHomeResponse;
import com.armi.project.domain.tablet.entity.VoiceState;

@Component
public class TabletHomeConverter {

	public TabletHomeResponse toResponse(
		Long patientId,
		String patientName,
		Long bedStationId,
		String tabletId,
		String roomCode,
		String bedNumber,
		String robotId,
		String robotStatus,
		boolean robotAvailable,
		boolean voiceRegistered,
		VoiceState voiceState,
		boolean hasActiveSession,
		boolean hasActiveMission,
		boolean hasActiveNurseCall
	) {
		return new TabletHomeResponse(
			patientId,
			patientName,
			bedStationId,
			tabletId,
			roomCode,
			bedNumber,
			robotId,
			robotStatus,
			robotAvailable,
			voiceRegistered,
			voiceState.name(),
			hasActiveSession,
			hasActiveMission,
			hasActiveNurseCall
		);
	}
}
