package com.armi.project.domain.tablet.facade;

import java.util.Optional;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.patient.dto.response.PatientHomeContext;
import com.armi.project.domain.patient.service.PatientService;
import com.armi.project.domain.robot.dto.response.RobotHomeContext;
import com.armi.project.domain.robot.service.RobotService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.tablet.converter.TabletHomeConverter;
import com.armi.project.domain.tablet.dto.response.TabletHomeResponse;
import com.armi.project.domain.tablet.entity.VoiceState;
import com.armi.project.domain.tablet.exception.TabletErrorCode;
import com.armi.project.domain.tablet.service.TabletService;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class TabletHomeFacade {

	private final TabletService tabletService;
	private final BedStationService bedStationService;
	private final PatientService patientService;
	private final RobotService robotService;
	private final SessionService sessionService;
	private final MissionService missionService;
	private final NurseCallService nurseCallService;
	private final TabletHomeConverter tabletHomeConverter;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	public TabletHomeResponse getHomeSnapshot(String tabletId, JwtAuthenticationPrincipal principal) {
		validateTabletAccess(tabletId, principal);

		tabletService.getActiveTablet(tabletId);
		BedStationHomeContext context = bedStationService.getHomeContextByTabletId(tabletId);

		PatientHomeContext patientContext = patientService.getHomeContext(context.patientId());
		RobotHomeContext robotContext = robotService.getHomeContext(context.robotId());

		Optional<Session> activeSession = sessionService.findActiveSession(tabletId);
		boolean hasActiveSession = activeSession.isPresent();

		TabletRuntimeStateStore runtimeStore = tabletRuntimeStateStoreProvider.getIfAvailable();
		boolean hasActiveMission;
		boolean hasActiveNurseCall;
		if (runtimeStore != null) {
			Optional<TabletRuntimeState> runtimeState = runtimeStore.findByTabletId(tabletId);
			hasActiveMission = runtimeState.map(TabletRuntimeState::hasActiveMission).orElse(false);
			hasActiveNurseCall = runtimeState.map(TabletRuntimeState::hasActiveNurseCall).orElse(false);
		} else {
			hasActiveMission = activeSession
				.map(session -> missionService.hasActiveMission(session.getSessionId()))
				.orElse(false);
			hasActiveNurseCall = nurseCallService.hasActiveNurseCall(context.patientId());
		}

		return tabletHomeConverter.toResponse(
			context.patientId(),
			patientContext.patientName(),
			context.bedStationId(),
			tabletId,
			context.roomCode(),
			context.bedNumber(),
			robotContext.robotId(),
			robotContext.robotStatus(),
			robotContext.robotAvailable(),
			patientContext.voiceRegistered(),
			VoiceState.IDLE,
			hasActiveSession,
			hasActiveMission,
			hasActiveNurseCall
		);
	}

	private void validateTabletAccess(String tabletId, JwtAuthenticationPrincipal principal) {
		if (principal == null || principal.tabletId() == null || !principal.tabletId().equals(tabletId)) {
			throw new BusinessException(TabletErrorCode.TABLET_ACCESS_DENIED);
		}
	}
}
