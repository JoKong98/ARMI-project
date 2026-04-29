package com.armi.project.domain.tablet.converter;

import com.armi.project.common.security.jwt.JwtProperties;
import com.armi.project.domain.bedstation.dto.response.BedStationSetupContext;
import com.armi.project.domain.tablet.dto.response.TabletSetupResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
public class TabletAuthConverter {

	private final JwtProperties jwtProperties;

	public TabletSetupResponse toResponse(
		String tabletId,
		BedStationSetupContext context,
		String accessToken
	) {
		return new TabletSetupResponse(
			tabletId,
			context.patientId(),
			context.bedStationId(),
			context.robotId(),
			accessToken,
			"Bearer",
			jwtProperties.tabletExpirationSeconds()
		);
	}
}
