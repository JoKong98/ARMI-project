package com.armi.project.domain.nursecall.facade;

import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.converter.NurseCallConverter;
import com.armi.project.domain.nursecall.dto.request.CreateNurseCallRequest;
import com.armi.project.domain.nursecall.dto.response.CreateNurseCallResponse;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.exception.NurseCallErrorCode;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.patient.service.PatientService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.service.RequestService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.tablet.exception.TabletErrorCode;
import com.armi.project.domain.tablet.service.TabletService;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class NurseCallFacade {

	private final TabletService tabletService;
	private final BedStationService bedStationService;
	private final PatientService patientService;
	private final SessionService sessionService;
	private final RequestService requestService;
	private final MissionService missionService;
	private final NurseCallService nurseCallService;
	private final ChatMessageService chatMessageService;
	private final NurseCallConverter nurseCallConverter;

	@Transactional
	public CreateNurseCallResponse createNurseCall(
		String tabletId,
		CreateNurseCallRequest request,
		JwtAuthenticationPrincipal principal
	) {
		validateTabletAccess(tabletId, principal);
		NurseCallPriority priority = parsePriority(request);

		tabletService.getActiveTablet(tabletId);
		BedStationHomeContext context = bedStationService.getHomeContextByTabletId(tabletId);
		patientService.validateAdmittedStatus(context.patientId());
		Session session = sessionService.findActiveSession(tabletId)
			.orElseThrow(() -> new BusinessException(NurseCallErrorCode.SESSION_NOT_FOUND));

		if (nurseCallService.hasActiveEmergencyNurseCall(context.patientId())) {
			throw new BusinessException(NurseCallErrorCode.ACTIVE_EMERGENCY_NURSE_CALL_CONFLICT);
		}

		Mission mission = prepareMission(request, session, context.patientId());
		createUserMessageIfNeeded(request, mission, session, context.patientId());
		NurseCall nurseCall = nurseCallService.createNurseCall(
			mission.getMissionId(),
			context.patientId(),
			priority
		);

		return nurseCallConverter.toCreateResponse(nurseCall, mission);
	}

	private void validateTabletAccess(String tabletId, JwtAuthenticationPrincipal principal) {
		if (principal == null || principal.tabletId() == null || !principal.tabletId().equals(tabletId)) {
			throw new BusinessException(TabletErrorCode.TABLET_ACCESS_DENIED);
		}
	}

	private NurseCallPriority parsePriority(CreateNurseCallRequest request) {
		if (request == null || request.priority() == null || request.priority().isBlank()) {
			throw new BusinessException(NurseCallErrorCode.INVALID_REQUEST);
		}
		try {
			return NurseCallPriority.valueOf(request.priority());
		} catch (IllegalArgumentException e) {
			throw new BusinessException(NurseCallErrorCode.INVALID_PRIORITY);
		}
	}

	private Mission prepareMission(CreateNurseCallRequest request, Session session, Long patientId) {
		if (request.missionId() != null) {
			Mission mission = missionService.findMission(request.missionId())
				.orElseThrow(() -> new BusinessException(NurseCallErrorCode.MISSION_NOT_FOUND));
			validateMissionSession(mission, session);
			return mission;
		}

		Request newRequest = requestService.createRequest(session.getSessionId(), patientId);
		return missionService.createMission(
			newRequest.getRequestId(),
			session.getSessionId(),
			TaskType.NURSE_CALL,
			Intent.CALL_NURSE,
			InputType.TOUCH
		);
	}

	private void validateMissionSession(Mission mission, Session session) {
		if (!mission.getSessionId().equals(session.getSessionId())) {
			throw new BusinessException(NurseCallErrorCode.MISSION_NOT_FOUND);
		}
	}

	private void createUserMessageIfNeeded(
		CreateNurseCallRequest request,
		Mission mission,
		Session session,
		Long patientId
	) {
		if (request.requestText() == null || request.requestText().isBlank()) {
			return;
		}
		chatMessageService.createUserMessage(
			mission.getRequestId(),
			session.getSessionId(),
			patientId,
			request.requestText()
		);
	}
}
