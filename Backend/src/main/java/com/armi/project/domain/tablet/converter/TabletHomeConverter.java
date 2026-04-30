package com.armi.project.domain.tablet.converter;

import org.springframework.stereotype.Component;

import com.armi.project.domain.tablet.dto.response.TabletHomeResponse;
import com.armi.project.domain.tablet.entity.VoiceState;

@Component
public class TabletHomeConverter {

	public TabletHomeResponse toResponse(
		String tabletId,
		Long patientId,
		Long bedStationId,
		String robotId,
		boolean robotAvailable,
		boolean hasActiveSession,
		boolean hasActiveMission,
		boolean hasActiveNurseCall,
		VoiceState voiceState
	) {
		return new TabletHomeResponse(
			patientId,
			bedStationId,
			tabletId,
			robotId,
			robotAvailable,
			hasActiveSession,
			hasActiveMission,
			hasActiveNurseCall,
			voiceState.name()
		);
	}
}
