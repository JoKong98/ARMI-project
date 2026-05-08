package com.armi.project.domain.nursecall.facade;

import java.time.OffsetDateTime;
import java.util.List;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Component;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.runtime.model.UpdateNurseCallRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.NurseCallRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.converter.NurseCallConverter;
import com.armi.project.domain.nursecall.dto.request.NurseCallStatusUpdateRequest;
import com.armi.project.domain.nursecall.dto.response.NurseCallListItemContext;
import com.armi.project.domain.nursecall.dto.response.NurseCallListResponse;
import com.armi.project.domain.nursecall.dto.response.NurseCallStatusUpdateResponse;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.nursecall.exception.NurseCallErrorCode;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.staff.exception.StaffErrorCode;
import com.armi.project.realtime.event.NurseCallEvent;
import com.armi.project.realtime.publisher.RealtimePublisher;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Component
@RequiredArgsConstructor
@Slf4j
public class StaffNurseCallFacade {

	private static final int DEFAULT_PAGE = 0;
	private static final int DEFAULT_SIZE = 20;

	private final NurseCallService nurseCallService;
	private final NurseCallConverter nurseCallConverter;
	private final MissionService missionService;
	private final SessionService sessionService;
	private final RealtimePublisher realtimePublisher;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;
	private final ObjectProvider<NurseCallRuntimeStateStore> nurseCallRuntimeStateStoreProvider;

	public NurseCallListResponse getNurseCallList(
		String status,
		String priority,
		Integer page,
		Integer size,
		JwtAuthenticationPrincipal principal
	) {
		validateStaffAccess(principal);

		NurseCallStatus statusFilter = parseStatus(status);
		NurseCallPriority priorityFilter = parsePriority(priority);
		Pageable pageable = PageRequest.of(resolvePage(page), resolveSize(size));
		List<NurseCallListItemContext> contexts = nurseCallService.getNurseCallList(
			statusFilter,
			priorityFilter,
			pageable
		);

		long all = nurseCallService.countNurseCalls(null, priorityFilter);
		long pending = nurseCallService.countNurseCalls(NurseCallStatus.PENDING, priorityFilter);
		long inProgress = nurseCallService.countNurseCalls(NurseCallStatus.IN_PROGRESS, priorityFilter);
		long resolved = nurseCallService.countNurseCalls(NurseCallStatus.RESOLVED, priorityFilter);

		return nurseCallConverter.toListResponse(contexts, all, pending, inProgress, resolved);
	}

	public NurseCallStatusUpdateResponse updateNurseCallStatus(
		Long nurseCallId,
		NurseCallStatusUpdateRequest request,
		JwtAuthenticationPrincipal principal
	) {
		validateStaffAccess(principal);
		NurseCallStatus status = parseRequiredStatus(request);
		NurseCall nurseCall = nurseCallService.updateNurseCallStatus(nurseCallId, status, principal.staffId());
		missionService.findMission(nurseCall.getMissionId()).ifPresent(mission -> {
			Session session = sessionService.getSession(mission.getSessionId());
			updateNurseCallRuntimeState(nurseCall, session.getBedStationId());
			updateTabletRuntimeState(session, mission.getMissionId(), nurseCall);
			realtimePublisher.publishNurseCallEvent(new NurseCallEvent(
				WebSocketEventType.NURSE_CALL_STATUS_CHANGED.name(),
				session.getTabletId(),
				nurseCall.getNurseCallId(),
				nurseCall.getMissionId(),
				mission.getRequestId(),
				mission.getSessionId(),
				nurseCall.getPatientId(),
				session.getBedStationId(),
				null,
				nurseCall.getNurseCallStatus(),
				nurseCall.getPriority(),
				nurseCall.getCreatedAt(),
				nurseCall.getResolvedAt(),
				nurseCall.getResolvedBy(),
				nurseCall.isCancelable(),
				"간호사 호출 상태가 변경되었습니다."
			));
		});
		return nurseCallConverter.toStatusUpdateResponse(nurseCall);
	}

	private void validateStaffAccess(JwtAuthenticationPrincipal principal) {
		if (principal == null || principal.tokenType() != TokenType.STAFF || principal.staffId() == null) {
			throw new BusinessException(StaffErrorCode.STAFF_ACCESS_DENIED);
		}
	}

	private NurseCallStatus parseStatus(String status) {
		if (status == null || status.isBlank()) {
			return null;
		}
		try {
			return NurseCallStatus.valueOf(status);
		} catch (IllegalArgumentException e) {
			throw new BusinessException(NurseCallErrorCode.INVALID_STATUS);
		}
	}

	private NurseCallStatus parseRequiredStatus(NurseCallStatusUpdateRequest request) {
		if (request == null || request.nurseCallStatus() == null || request.nurseCallStatus().isBlank()) {
			throw new BusinessException(NurseCallErrorCode.INVALID_STATUS);
		}
		return parseStatus(request.nurseCallStatus());
	}

	private NurseCallPriority parsePriority(String priority) {
		if (priority == null || priority.isBlank()) {
			return null;
		}
		try {
			return NurseCallPriority.valueOf(priority);
		} catch (IllegalArgumentException e) {
			throw new BusinessException(NurseCallErrorCode.INVALID_PRIORITY);
		}
	}

	private int resolvePage(Integer page) {
		if (page == null) {
			return DEFAULT_PAGE;
		}
		if (page < 0) {
			throw new BusinessException(NurseCallErrorCode.INVALID_REQUEST);
		}
		return page;
	}

	private int resolveSize(Integer size) {
		if (size == null) {
			return DEFAULT_SIZE;
		}
		if (size <= 0) {
			throw new BusinessException(NurseCallErrorCode.INVALID_REQUEST);
		}
		return size;
	}

	private void updateNurseCallRuntimeState(NurseCall nurseCall, Long bedStationId) {
		NurseCallRuntimeStateStore store = nurseCallRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		safeRuntimeUpdate("staff nurse call runtime update", () -> store.update(new UpdateNurseCallRuntimeStateCommand(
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

	private void updateTabletRuntimeState(Session session, Long missionId, NurseCall nurseCall) {
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		boolean terminal = nurseCall.getNurseCallStatus() == NurseCallStatus.RESOLVED
			|| nurseCall.getNurseCallStatus() == NurseCallStatus.CANCELED;
		safeRuntimeUpdate("staff nurse call tablet runtime update", () -> store.update(new UpdateTabletRuntimeStateCommand(
			session.getTabletId(),
			session.getPatientId(),
			session.getBedStationId(),
			null,
			session.getSessionId(),
			missionId,
			terminal ? null : nurseCall.getNurseCallId(),
			true,
			true,
			!terminal,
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
