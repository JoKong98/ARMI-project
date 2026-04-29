package com.armi.project.domain.tablet.converter;

import com.armi.project.domain.bedstation.dto.response.BedStationSetupContext;
import com.armi.project.domain.tablet.dto.response.TabletSetupResponse;
import org.springframework.stereotype.Component;

@Component
public class TabletAuthConverter {

	public TabletSetupResponse toResponse(
		String tabletId,
		BedStationSetupContext context,
		String accessToken,
		long expiresIn
	) {
		return new TabletSetupResponse(
			tabletId,
			context.patientId(),
			context.bedStationId(),
			context.robotId(),
			accessToken,
			"Bearer",
			expiresIn
		);
	}
}
