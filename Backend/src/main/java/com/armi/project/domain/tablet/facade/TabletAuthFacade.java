package com.armi.project.domain.tablet.facade;

import com.armi.project.common.config.TabletSetupProperties;
import com.armi.project.common.exception.AuthErrorCode;
import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.jwt.JwtProperties;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.domain.bedstation.dto.response.BedStationSetupContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.tablet.converter.TabletAuthConverter;
import com.armi.project.domain.tablet.dto.request.TabletSetupRequest;
import com.armi.project.domain.tablet.dto.response.TabletSetupResponse;
import com.armi.project.domain.tablet.entity.Tablet;
import com.armi.project.domain.tablet.service.TabletService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.security.MessageDigest;

@Component
@RequiredArgsConstructor
public class TabletAuthFacade {

	private final TabletSetupProperties tabletSetupProperties;
	private final TabletService tabletService;
	private final BedStationService bedStationService;
	private final JwtProvider jwtProvider;
	private final JwtProperties jwtProperties;
	private final TabletAuthConverter tabletAuthConverter;

	public TabletSetupResponse setupTablet(TabletSetupRequest request) {
		validateSetupPassword(request.setupPassword());

		Tablet tablet = tabletService.getActiveTablet(request.tabletId());
		BedStationSetupContext context = bedStationService.getBedStationContextByTabletId(request.tabletId());
		String token = jwtProvider.issueTabletToken(tablet.getTabletId(), context.patientId(), context.bedStationId());

		return tabletAuthConverter.toResponse(tablet.getTabletId(), context, token, jwtProperties.tabletExpirationSeconds());
	}

	private void validateSetupPassword(String inputPassword) {
		boolean matches = MessageDigest.isEqual(
			inputPassword.getBytes(),
			tabletSetupProperties.setupPassword().getBytes()
		);
		if (!matches) {
			throw new BusinessException(AuthErrorCode.INVALID_TABLET_SETUP_PASSWORD);
		}
	}
}
