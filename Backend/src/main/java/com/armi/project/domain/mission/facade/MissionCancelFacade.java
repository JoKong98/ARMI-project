package com.armi.project.domain.mission.facade;

import java.time.OffsetDateTime;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.mission.converter.MissionStateConverter;
import com.armi.project.domain.mission.dto.request.CancelMissionRequest;
import com.armi.project.domain.mission.dto.response.CancelMissionResponse;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.exception.MissionErrorCode;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.exception.SessionErrorCode;
import com.armi.project.domain.session.repository.SessionRepository;
import com.armi.project.realtime.event.MissionEvent;
import com.armi.project.realtime.event.TabletEvent;
import com.armi.project.realtime.publisher.RealtimePublisher;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Component
@RequiredArgsConstructor
@Slf4j
public class MissionCancelFacade {

	private static final String DEFAULT_CANCEL_REASON = "사용자 요청으로 취소되었습니다.";
	private static final WebSocketEventType EVENT_TYPE_MISSION_CANCELED = WebSocketEventType.MISSION_CANCELED;
	private static final String CANCEL_MESSAGE = "미션이 취소되었습니다.";

	private final MissionService missionService;
	private final SessionRepository sessionRepository;
	private final MissionStateConverter missionStateConverter;
	private final ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;
	private final ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;
	private final ObjectProvider<RealtimePublisher> realtimePublisherProvider;

	@Transactional
	public CancelMissionResponse cancel(
		Long missionId,
		CancelMissionRequest request,
		JwtAuthenticationPrincipal principal
	) {
		Mission mission = missionService.getMission(missionId);
		validateCancelable(mission);

		String previousStatus = mission.getMissionStatus().name();
		String cancelReason = resolveReason(request);

		Session session = sessionRepository.findById(mission.getSessionId())
			.orElseThrow(() -> new BusinessException(SessionErrorCode.SESSION_NOT_FOUND));

		validateAccess(principal, session.getTabletId());

		OffsetDateTime canceledAt = OffsetDateTime.now();
		Mission canceled = missionService.cancelMission(missionId, cancelReason);

		updateMissionRuntimeState(canceled, session, cancelReason, canceledAt);
		updateRobotRuntimeState(canceled, canceledAt);
		updateTabletRuntimeState(session, canceledAt);
		publishCanceledEvent(canceled, session.getTabletId(), cancelReason, canceledAt);

		return missionStateConverter.toCancelResponse(canceled, session.getTabletId(), previousStatus, canceledAt);
	}

	private void validateCancelable(Mission mission) {
		if (mission.getMissionStatus().isTerminal()) {
			throw new BusinessException(MissionErrorCode.MISSION_ALREADY_FINISHED);
		}
		if (!mission.getMissionStatus().canTransitionTo(MissionStatus.CANCELED)) {
			throw new BusinessException(MissionErrorCode.INVALID_CANCEL_STATUS);
		}
	}

	private void validateAccess(JwtAuthenticationPrincipal principal, String tabletId) {
		if (principal == null) {
			throw new BusinessException(MissionErrorCode.MISSION_ACCESS_DENIED);
		}
		if (principal.tokenType() == TokenType.TABLET && !tabletId.equals(principal.tabletId())) {
			throw new BusinessException(MissionErrorCode.MISSION_ACCESS_DENIED);
		}
	}

	private String resolveReason(CancelMissionRequest request) {
		if (request == null || request.cancelReason() == null || request.cancelReason().isBlank()) {
			return DEFAULT_CANCEL_REASON;
		}
		return request.cancelReason();
	}

	private void updateMissionRuntimeState(
		Mission mission,
		Session session,
		String cancelReason,
		OffsetDateTime updatedAt
	) {
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		safeRuntimeUpdate("mission cancel mission runtime update", () -> store.update(new UpdateMissionRuntimeStateCommand(
			mission.getMissionId(),
			mission.getRequestId(),
			mission.getSessionId(),
			session.getPatientId(),
			session.getTabletId(),
			session.getBedStationId(),
			null,
			mission.getIntent(),
			MissionStatus.CANCELED,
			null,
			null,
			null,
			null,
			null,
			null,
			CANCEL_MESSAGE,
			null,
			null,
			cancelReason,
			updatedAt
		)));
	}

	private void updateTabletRuntimeState(Session session, OffsetDateTime updatedAt) {
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		safeRuntimeUpdate("mission cancel tablet runtime update", () -> store.update(new UpdateTabletRuntimeStateCommand(
			session.getTabletId(),
			session.getPatientId(),
			session.getBedStationId(),
			null,
			session.getSessionId(),
			null,
			null,
			true,
			false,
			false,
			updatedAt
		)));
	}

	private void updateRobotRuntimeState(Mission mission, OffsetDateTime updatedAt) {
		MissionRuntimeStateStore missionStore = missionRuntimeStateStoreProvider.getIfAvailable();
		RobotRuntimeStateStore robotStore = robotRuntimeStateStoreProvider.getIfAvailable();
		if (missionStore == null || robotStore == null) {
			return;
		}
		MissionRuntimeState runtimeState = missionStore.findByMissionId(mission.getMissionId()).orElse(null);
		if (runtimeState == null || runtimeState.robotId() == null || runtimeState.robotId().isBlank()) {
			return;
		}
		safeRuntimeUpdate("mission cancel robot runtime update", () -> robotStore.update(new UpdateRobotRuntimeStateCommand(
			runtimeState.robotId(),
			RobotRuntimeStatus.STOPPED,
			mission.getMissionId(),
			RobotTaskStatus.CANCELED,
			null,
			updatedAt
		)));
	}

	private void publishCanceledEvent(Mission mission, String tabletId, String cancelReason, OffsetDateTime occurredAt) {
		RealtimePublisher publisher = realtimePublisherProvider.getIfAvailable();
		if (publisher == null) {
			return;
		}
		MissionEvent missionEvent = new MissionEvent(
			EVENT_TYPE_MISSION_CANCELED.name(),
			mission.getMissionId(),
			mission.getRequestId(),
			mission.getSessionId(),
			tabletId,
			mission.getMissionStatus().name(),
			cancelReason,
			CANCEL_MESSAGE,
			occurredAt
		);
		TabletEvent tabletEvent = new TabletEvent(
			EVENT_TYPE_MISSION_CANCELED.name(),
			mission.getMissionId(),
			mission.getRequestId(),
			mission.getSessionId(),
			tabletId,
			mission.getMissionStatus().name(),
			cancelReason,
			CANCEL_MESSAGE,
			occurredAt
		);
		publisher.publishToMission(mission.getMissionId(), missionEvent);
		publisher.publishToTablet(tabletId, tabletEvent);
	}

	private void safeRuntimeUpdate(String operation, Runnable update) {
		try {
			update.run();
		} catch (RuntimeException e) {
			log.warn("Redis runtime update 실패를 무시합니다. operation={}", operation, e);
		}
	}
}
