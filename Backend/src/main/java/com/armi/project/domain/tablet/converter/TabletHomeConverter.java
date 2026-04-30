package com.armi.project.domain.tablet.converter;

import java.util.List;

import org.springframework.stereotype.Component;

import com.armi.project.domain.quickaction.entity.QuickAction;
import com.armi.project.domain.tablet.dto.response.QuickActionItem;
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
		VoiceState voiceState,
		List<QuickAction> quickActions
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
			voiceState.name(),
			quickActions.stream()
				.map(action -> new QuickActionItem(action.getCode(), action.getLabel()))
				.toList()
		);
	}
}
