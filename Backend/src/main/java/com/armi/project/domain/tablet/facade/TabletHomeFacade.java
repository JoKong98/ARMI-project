package com.armi.project.domain.tablet.facade;

import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Component;

import com.armi.project.domain.bedstation.dto.response.BedStationSetupContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.quickaction.entity.QuickAction;
import com.armi.project.domain.quickaction.service.QuickActionService;
import com.armi.project.domain.robot.service.RobotService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.tablet.converter.TabletHomeConverter;
import com.armi.project.domain.tablet.dto.response.TabletHomeResponse;
import com.armi.project.domain.tablet.entity.VoiceState;
import com.armi.project.domain.tablet.service.TabletService;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class TabletHomeFacade {

	private final TabletService tabletService;
	private final BedStationService bedStationService;
	private final RobotService robotService;
	private final SessionService sessionService;
	private final MissionService missionService;
	private final NurseCallService nurseCallService;
	private final QuickActionService quickActionService;
	private final TabletHomeConverter tabletHomeConverter;

	public TabletHomeResponse getHomeSnapshot(String tabletId) {
		tabletService.getActiveTablet(tabletId);
		BedStationSetupContext context = bedStationService.getBedStationContextByTabletId(tabletId);

		boolean robotAvailable = robotService.isRobotAvailable(context.robotId());

		Optional<Session> activeSession = sessionService.findActiveSession(tabletId);
		boolean hasActiveSession = activeSession.isPresent();
		boolean hasActiveMission = activeSession
			.map(session -> missionService.hasActiveMission(session.getSessionId()))
			.orElse(false);
		boolean hasActiveNurseCall = nurseCallService.hasActiveNurseCall(context.patientId());

		List<QuickAction> quickActions = quickActionService.getActiveQuickActions();

		return tabletHomeConverter.toResponse(
			tabletId,
			context.patientId(),
			context.bedStationId(),
			context.robotId(),
			robotAvailable,
			hasActiveSession,
			hasActiveMission,
			hasActiveNurseCall,
			VoiceState.IDLE,
			quickActions
		);
	}
}
