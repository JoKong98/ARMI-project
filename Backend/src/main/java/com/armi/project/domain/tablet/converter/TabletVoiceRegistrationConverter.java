package com.armi.project.domain.tablet.converter;

import org.springframework.stereotype.Component;

import com.armi.project.domain.tablet.dto.response.VoiceRegistrationCompleteResponse;
import com.armi.project.domain.tablet.entity.VoiceState;

@Component
public class TabletVoiceRegistrationConverter {

	public VoiceRegistrationCompleteResponse toResponse(String tabletId, Long patientId) {
		return new VoiceRegistrationCompleteResponse(
			tabletId,
			patientId,
			true,
			VoiceState.IDLE.name()
		);
	}
}
