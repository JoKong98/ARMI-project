package com.armi.project.domain.tablet.facade;

import org.springframework.stereotype.Component;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.patient.service.PatientService;
import com.armi.project.domain.tablet.converter.TabletVoiceRegistrationConverter;
import com.armi.project.domain.tablet.dto.response.VoiceRegistrationCompleteResponse;
import com.armi.project.domain.tablet.exception.TabletErrorCode;
import com.armi.project.domain.tablet.service.TabletService;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class TabletVoiceRegistrationFacade {

	private final TabletService tabletService;
	private final BedStationService bedStationService;
	private final PatientService patientService;
	private final TabletVoiceRegistrationConverter tabletVoiceRegistrationConverter;

	public VoiceRegistrationCompleteResponse completeVoiceRegistration(
		String tabletId,
		JwtAuthenticationPrincipal principal
	) {
		validateTabletAccess(tabletId, principal);

		tabletService.getActiveTablet(tabletId);
		BedStationHomeContext context = bedStationService.getHomeContextByTabletId(tabletId);
		patientService.completeVoiceRegistration(context.patientId());

		return tabletVoiceRegistrationConverter.toResponse(tabletId, context.patientId());
	}

	private void validateTabletAccess(String tabletId, JwtAuthenticationPrincipal principal) {
		if (principal == null || principal.tabletId() == null || !principal.tabletId().equals(tabletId)) {
			throw new BusinessException(TabletErrorCode.TABLET_ACCESS_DENIED);
		}
	}
}
