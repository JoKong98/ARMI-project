package com.armi.project.domain.mission.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.ApplicationEventPublisher;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.mission.converter.MissionStateConverter;
import com.armi.project.domain.mission.dto.request.CancelMissionRequest;
import com.armi.project.domain.mission.dto.response.CancelMissionResponse;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.exception.MissionErrorCode;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.realtime.event.spring.MissionCanceledSpringEvent;

@ExtendWith(MockitoExtension.class)
class MissionCancelFacadeTest {

	private static final Long MISSION_ID = 5001L;
	private static final Long REQUEST_ID = 7001L;
	private static final Long SESSION_ID = 3001L;
	private static final String TABLET_ID = "TAB-05";
	private static final String CANCEL_REASON = "user cancel";

	@Mock
	private MissionService missionService;

	@Mock
	private SessionService sessionService;

	@Mock
	private MissionStateConverter missionStateConverter;

	@Mock
	private ApplicationEventPublisher eventPublisher;

	@Mock
	private ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;

	@Mock
	private MissionRuntimeStateStore missionRuntimeStateStore;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

	@Mock
	private RobotRuntimeStateStore robotRuntimeStateStore;

	@Test
	@DisplayName("진행 중인 미션을 취소하고 상태 전이와 이벤트를 처리한다")
	void cancel_success() {
		MissionCancelFacade facade = createFacade();
		Mission mission = createMission(MissionStatus.READY);
		Mission canceledMission = createMission(MissionStatus.CANCELED);
		setField(canceledMission, "failReason", CANCEL_REASON);
		Session session = createSession();

		when(missionService.getMission(MISSION_ID)).thenReturn(mission);
		when(sessionService.getSession(SESSION_ID)).thenReturn(session);
		when(missionService.cancelMission(MISSION_ID, CANCEL_REASON)).thenReturn(canceledMission);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(robotRuntimeStateStoreProvider.getIfAvailable()).thenReturn(robotRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(MISSION_ID)).thenReturn(Optional.of(new MissionRuntimeState(
			MISSION_ID, REQUEST_ID, SESSION_ID, 101L, TABLET_ID, 12L,
			null, Intent.DELIVER_OBJECT, MissionStatus.READY,
			null, null, null, null, null,
			RobotTaskStatus.DETECTING, null, null, null, null,
			OffsetDateTime.now()
		)));
		when(missionStateConverter.toCancelResponse(any(), any(), any(), any()))
			.thenReturn(new CancelMissionResponse(MISSION_ID, REQUEST_ID, SESSION_ID, TABLET_ID, MissionStatus.READY.name(), MissionStatus.CANCELED.name(), OffsetDateTime.now()));

		CancelMissionResponse response = facade.cancel(MISSION_ID, new CancelMissionRequest(CANCEL_REASON), createTabletPrincipal());

		assertThat(response.missionId()).isEqualTo(MISSION_ID);
		assertThat(response.missionStatus()).isEqualTo(MissionStatus.CANCELED.name());
		verify(eventPublisher, times(1)).publishEvent(any(MissionCanceledSpringEvent.class));
	}

	@Test
	@DisplayName("mission cancel publishes MissionCanceledSpringEvent with correct data")
	void cancel_success_publishesMissionCanceledSpringEvent() {
		MissionCancelFacade facade = createFacade();
		Mission mission = createMission(MissionStatus.READY);
		Mission canceledMission = createMission(MissionStatus.CANCELED);
		setField(canceledMission, "failReason", CANCEL_REASON);
		Session session = createSession();

		when(missionService.getMission(MISSION_ID)).thenReturn(mission);
		when(sessionService.getSession(SESSION_ID)).thenReturn(session);
		when(missionService.cancelMission(MISSION_ID, CANCEL_REASON)).thenReturn(canceledMission);
		when(missionStateConverter.toCancelResponse(any(), any(), any(), any()))
			.thenReturn(new CancelMissionResponse(MISSION_ID, REQUEST_ID, SESSION_ID, TABLET_ID, MissionStatus.READY.name(), MissionStatus.CANCELED.name(), OffsetDateTime.now()));

		facade.cancel(MISSION_ID, new CancelMissionRequest(CANCEL_REASON), createTabletPrincipal());

		ArgumentCaptor<Object> springEventCaptor = ArgumentCaptor.forClass(Object.class);
		verify(eventPublisher, times(1)).publishEvent(springEventCaptor.capture());
		assertThat(springEventCaptor.getValue()).isInstanceOf(MissionCanceledSpringEvent.class);
		MissionCanceledSpringEvent springEvent = (MissionCanceledSpringEvent) springEventCaptor.getValue();
		assertThat(springEvent.missionId()).isEqualTo(MISSION_ID);
		assertThat(springEvent.tabletId()).isEqualTo(TABLET_ID);
		assertThat(springEvent.missionEvent().eventType()).isEqualTo("MISSION_CANCELED");
		assertThat(springEvent.missionEvent().cancelReason()).isEqualTo(CANCEL_REASON);
		assertThat(springEvent.missionEvent().missionStatus()).isEqualTo("CANCELED");
	}

	@Test
	@DisplayName("이미 종료된 미션이면 상태를 변경하지 않고 종료 정보를 반환한다")
	void cancel_alreadyCanceled_returnsCurrentStatus() {
		MissionCancelFacade facade = createFacade();
		Mission mission = createMission(MissionStatus.CANCELED);

		when(missionService.getMission(MISSION_ID)).thenReturn(mission);

		assertThatThrownBy(() -> facade.cancel(MISSION_ID, new CancelMissionRequest(CANCEL_REASON), createTabletPrincipal()))
			.isInstanceOf(BusinessException.class)
			.hasFieldOrPropertyWithValue("errorCode", MissionErrorCode.MISSION_ALREADY_FINISHED);

		verify(missionService, times(0)).cancelMission(anyLong(), anyString());
	}

	@Test
	@DisplayName("취소 처리 중 런타임 업데이트 실패는 무시하고 핵심 로직을 완수한다")
	void cancel_runtimeUpdateFailure_ignoresException() {
		MissionCancelFacade facade = createFacade();
		Mission mission = createMission(MissionStatus.READY);
		Mission canceledMission = createMission(MissionStatus.CANCELED);
		setField(canceledMission, "failReason", CANCEL_REASON);
		Session session = createSession();

		when(missionService.getMission(MISSION_ID)).thenReturn(mission);
		when(sessionService.getSession(SESSION_ID)).thenReturn(session);
		when(missionService.cancelMission(MISSION_ID, CANCEL_REASON)).thenReturn(canceledMission);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionStateConverter.toCancelResponse(any(), any(), any(), any()))
			.thenReturn(new CancelMissionResponse(MISSION_ID, REQUEST_ID, SESSION_ID, TABLET_ID, MissionStatus.READY.name(), MissionStatus.CANCELED.name(), OffsetDateTime.now()));
		doThrow(new RuntimeException("redis down")).when(missionRuntimeStateStore).update(any(UpdateMissionRuntimeStateCommand.class));

		CancelMissionResponse response = facade.cancel(MISSION_ID, new CancelMissionRequest(CANCEL_REASON), createTabletPrincipal());

		assertThat(response.missionStatus()).isEqualTo(MissionStatus.CANCELED.name());
	}

	private MissionCancelFacade createFacade() {
		return new MissionCancelFacade(
			missionService,
			sessionService,
			missionStateConverter,
			missionRuntimeStateStoreProvider,
			robotRuntimeStateStoreProvider,
			tabletRuntimeStateStoreProvider,
			eventPublisher
		);
	}

	private Mission createMission(MissionStatus missionStatus) {
		Mission mission = Mission.create(
			REQUEST_ID,
			SESSION_ID,
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			InputType.TOUCH
		);
		setField(mission, "missionId", MISSION_ID);
		setField(mission, "missionStatus", missionStatus);
		return mission;
	}

	private Session createSession() {
		Session session = Session.create(101L, TABLET_ID, 12L);
		setField(session, "sessionId", SESSION_ID);
		return session;
	}

	private JwtAuthenticationPrincipal createTabletPrincipal() {
		return new JwtAuthenticationPrincipal(TABLET_ID, TokenType.TABLET, TABLET_ID, 101L, 12L, null, null, null, null);
	}
}
