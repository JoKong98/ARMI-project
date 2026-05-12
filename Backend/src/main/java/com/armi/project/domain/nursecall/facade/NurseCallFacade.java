package com.armi.project.domain.nursecall.facade;

import java.time.OffsetDateTime;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.runtime.model.UpdateNurseCallRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.NurseCallRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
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
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.request.service.RequestService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.tablet.exception.TabletErrorCode;
import com.armi.project.domain.tablet.service.TabletService;
import com.armi.project.realtime.event.NurseCallEvent;
import com.armi.project.realtime.event.spring.NurseCallCreatedSpringEvent;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Component
@RequiredArgsConstructor
@Slf4j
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
	private final ApplicationEventPublisher eventPublisher;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;
	private final ObjectProvider<NurseCallRuntimeStateStore> nurseCallRuntimeStateStoreProvider;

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

		if (priority == NurseCallPriority.EMERGENCY && nurseCallService.hasActiveEmergencyNurseCall(context.patientId())) {
			throw new BusinessException(NurseCallErrorCode.ACTIVE_EMERGENCY_NURSE_CALL_CONFLICT);
		}

		boolean isDirectCall = (request.missionId() == null);
		Mission mission = prepareMission(request, session, context.patientId());
		createUserMessageIfNeeded(request, mission, session, context.patientId());
		NurseCall nurseCall = nurseCallService.createNurseCall(
			mission.getMissionId(),
			context.patientId(),
			priority
		);
		if (isDirectCall) {
			Request newRequest = requestService.getRequest(mission.getRequestId());
			requestService.changeStatus(newRequest, RequestStatus.COMPLETED);
			missionService.changeStatus(mission, MissionStatus.COMPLETED);
		}

		updateNurseCallRuntimeState(nurseCall, context.bedStationId());
		updateTabletRuntimeState(tabletId, session, mission, nurseCall, isDirectCall);
		eventPublisher.publishEvent(new NurseCallCreatedSpringEvent(new NurseCallEvent(
			WebSocketEventType.NURSE_CALL_CREATED.name(),
			tabletId,
			nurseCall.getNurseCallId(),
			mission.getMissionId(),
			mission.getRequestId(),
			session.getSessionId(),
			context.patientId(),
			context.bedStationId(),
			context.roomCode(),
			nurseCall.getNurseCallStatus(),
			nurseCall.getPriority(),
			nurseCall.getCreatedAt(),
			nurseCall.getResolvedAt(),
			null,
			nurseCall.isCancelable(),
			"간호사 호출이 생성되었습니다."
		)));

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

	private void updateNurseCallRuntimeState(NurseCall nurseCall, Long bedStationId) {
		NurseCallRuntimeStateStore store = nurseCallRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		safeRuntimeUpdate("nurse call create runtime update", () -> store.update(new UpdateNurseCallRuntimeStateCommand(
			nurseCall.getNurseCallId(),
			nurseCall.getMissionId(),
			nurseCall.getPatientId(),
			bedStationId,
			nurseCall.getPriority(),
			nurseCall.getNurseCallStatus(),
			nurseCall.getResolvedBy(),
			nurseCall.getCreatedAt(),
			nurseCall.getResolvedAt(),
			OffsetDateTime.now()
		)));
	}

	private void updateTabletRuntimeState(
		String tabletId, Session session, Mission mission, NurseCall nurseCall, boolean isDirectCall
	) {
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		safeRuntimeUpdate("nurse call create tablet runtime update", () -> store.update(new UpdateTabletRuntimeStateCommand(
			tabletId,
			session.getPatientId(),
			session.getBedStationId(),
			null,
			session.getSessionId(),
			isDirectCall ? null : mission.getMissionId(),
			nurseCall.getNurseCallId(),
			true,
			!isDirectCall,
			true,
			OffsetDateTime.now()
		)));
	}

	private void safeRuntimeUpdate(String operation, Runnable update) {
		try {
			update.run();
		} catch (RuntimeException e) {
			log.warn("Redis runtime update 실패를 무시합니다. operation={}", operation, e);
		}
	}
}
