package com.armi.project.domain.nursecall.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.data.domain.PageRequest;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.runtime.model.UpdateNurseCallRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.NurseCallRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.TaskType;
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

@ExtendWith(MockitoExtension.class)
class StaffNurseCallFacadeTest {

	@Mock
	private NurseCallService nurseCallService;

	@Mock
	private MissionService missionService;

	@Mock
	private SessionService sessionService;

	@Mock
	private RealtimePublisher realtimePublisher;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<NurseCallRuntimeStateStore> nurseCallRuntimeStateStoreProvider;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

	@Mock
	private NurseCallRuntimeStateStore nurseCallRuntimeStateStore;

	@Test
	@DisplayName("간호사 호출 목록을 필터링해 조회한다")
	void getNurseCallList_success() {
		StaffNurseCallFacade facade = createFacade();
		NurseCallListItemContext context = createContext();
		PageRequest pageable = PageRequest.of(0, 10);

		when(nurseCallService.getNurseCallList(
			NurseCallStatus.PENDING,
			NurseCallPriority.EMERGENCY,
			pageable
		)).thenReturn(List.of(context));
		when(nurseCallService.countNurseCalls(null, NurseCallPriority.EMERGENCY)).thenReturn(15L);
		when(nurseCallService.countNurseCalls(NurseCallStatus.PENDING, NurseCallPriority.EMERGENCY)).thenReturn(3L);
		when(nurseCallService.countNurseCalls(NurseCallStatus.IN_PROGRESS, NurseCallPriority.EMERGENCY)).thenReturn(2L);
		when(nurseCallService.countNurseCalls(NurseCallStatus.RESOLVED, NurseCallPriority.EMERGENCY)).thenReturn(10L);

		NurseCallListResponse response = facade.getNurseCallList(
			"PENDING",
			"EMERGENCY",
			0,
			10,
			createStaffPrincipal()
		);

		assertThat(response.summary().all()).isEqualTo(15L);
		assertThat(response.summary().pending()).isEqualTo(3L);
		assertThat(response.items()).hasSize(1);
		assertThat(response.items().get(0).patientName()).isEqualTo("김수현");
		assertThat(response.items().get(0).priority()).isEqualTo("EMERGENCY");
	}

	@Test
	@DisplayName("STAFF 토큰이 아니면 STAFF_ACCESS_DENIED 예외가 발생한다")
	void getNurseCallList_accessDenied() {
		StaffNurseCallFacade facade = createFacade();
		JwtAuthenticationPrincipal principal = new JwtAuthenticationPrincipal(
			"TAB-05",
			TokenType.TABLET,
			"TAB-05",
			101L,
			12L,
			null,
			null,
			null,
			null
		);

		assertThatThrownBy(() -> facade.getNurseCallList(null, null, null, null, principal))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(StaffErrorCode.STAFF_ACCESS_DENIED));
	}

	@Test
	@DisplayName("유효하지 않은 status 필터면 INVALID_STATUS 예외가 발생한다")
	void getNurseCallList_invalidStatus() {
		StaffNurseCallFacade facade = createFacade();

		assertThatThrownBy(() -> facade.getNurseCallList("DONE", null, null, null, createStaffPrincipal()))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.INVALID_STATUS));
	}

	@Test
	@DisplayName("유효하지 않은 priority 필터면 INVALID_PRIORITY 예외가 발생한다")
	void getNurseCallList_invalidPriority() {
		StaffNurseCallFacade facade = createFacade();

		assertThatThrownBy(() -> facade.getNurseCallList(null, "URGENT", null, null, createStaffPrincipal()))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.INVALID_PRIORITY));
	}

	@Test
	@DisplayName("의료진이 간호사 호출 상태를 변경하면 상태 변경 이벤트를 발행한다")
	void updateNurseCallStatus_success() {
		StaffNurseCallFacade facade = createFacade();
		NurseCall nurseCall = NurseCall.create(5008L, 101L, NurseCallPriority.EMERGENCY);
		setField(nurseCall, "nurseCallId", 9001L);
		nurseCall.changeStatus(NurseCallStatus.IN_PROGRESS, 1L);
		nurseCall.changeStatus(NurseCallStatus.RESOLVED, 1L);
		Mission mission = Mission.create(7003L, 3001L, TaskType.NURSE_CALL, Intent.CALL_NURSE, InputType.TOUCH);
		setField(mission, "missionId", 5008L);
		Session session = Session.create(101L, "TAB-05", 12L);
		setField(session, "sessionId", 3001L);

		when(nurseCallService.updateNurseCallStatus(9001L, NurseCallStatus.RESOLVED, 1L)).thenReturn(nurseCall);
		when(missionService.findMission(5008L)).thenReturn(Optional.of(mission));
		when(sessionService.getSession(3001L)).thenReturn(session);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(nurseCallRuntimeStateStoreProvider.getIfAvailable()).thenReturn(nurseCallRuntimeStateStore);

		NurseCallStatusUpdateResponse response = facade.updateNurseCallStatus(
			9001L,
			new NurseCallStatusUpdateRequest("RESOLVED"),
			createStaffPrincipal()
		);

		assertThat(response.nurseCallId()).isEqualTo(9001L);
		assertThat(response.nurseCallStatus()).isEqualTo("RESOLVED");
		assertThat(response.resolvedBy()).isEqualTo(1L);

		ArgumentCaptor<NurseCallEvent> eventCaptor = ArgumentCaptor.forClass(NurseCallEvent.class);
		verify(realtimePublisher).publishNurseCallEvent(eventCaptor.capture());
		NurseCallEvent event = eventCaptor.getValue();
		assertThat(event.eventType()).isEqualTo(WebSocketEventType.NURSE_CALL_STATUS_CHANGED.name());
		assertThat(event.tabletId()).isEqualTo("TAB-05");
		assertThat(event.nurseCallId()).isEqualTo(9001L);
		assertThat(event.missionId()).isEqualTo(5008L);
		assertThat(event.requestId()).isEqualTo(7003L);
		assertThat(event.sessionId()).isEqualTo(3001L);
		assertThat(event.patientId()).isEqualTo(101L);
		assertThat(event.bedStationId()).isEqualTo(12L);
		assertThat(event.nurseCallStatus()).isEqualTo(NurseCallStatus.RESOLVED);
		assertThat(event.priority()).isEqualTo(NurseCallPriority.EMERGENCY);
		assertThat(event.createdAt()).isNotNull();
		assertThat(event.resolvedAt()).isNotNull();
		assertThat(event.resolvedBy()).isEqualTo(1L);
		assertThat(event.cancelEnabled()).isFalse();
		assertThat(event.message()).isEqualTo("간호사 호출 상태가 변경되었습니다.");
		ArgumentCaptor<UpdateNurseCallRuntimeStateCommand> nurseCallRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateNurseCallRuntimeStateCommand.class);
		verify(nurseCallRuntimeStateStore).update(nurseCallRuntimeCaptor.capture());
		assertThat(nurseCallRuntimeCaptor.getValue().nurseCallId()).isEqualTo(9001L);
		assertThat(nurseCallRuntimeCaptor.getValue().nurseCallStatus()).isEqualTo(NurseCallStatus.RESOLVED);
		assertThat(nurseCallRuntimeCaptor.getValue().resolvedAt()).isNotNull();
		ArgumentCaptor<UpdateTabletRuntimeStateCommand> tabletRuntimeCaptor =
			ArgumentCaptor.forClass(UpdateTabletRuntimeStateCommand.class);
		verify(tabletRuntimeStateStore).update(tabletRuntimeCaptor.capture());
		assertThat(tabletRuntimeCaptor.getValue().tabletId()).isEqualTo("TAB-05");
		assertThat(tabletRuntimeCaptor.getValue().sessionId()).isEqualTo(3001L);
		assertThat(tabletRuntimeCaptor.getValue().missionId()).isEqualTo(5008L);
		assertThat(tabletRuntimeCaptor.getValue().nurseCallId()).isNull();
		assertThat(tabletRuntimeCaptor.getValue().hasActiveSession()).isTrue();
		assertThat(tabletRuntimeCaptor.getValue().hasActiveMission()).isTrue();
		assertThat(tabletRuntimeCaptor.getValue().hasActiveNurseCall()).isFalse();
	}

	@Test
	@DisplayName("Redis runtime update failure does not break nurse call status change")
	void updateNurseCallStatus_runtimeUpdateFailure_doesNotBreakFlow() {
		StaffNurseCallFacade facade = createFacade();
		NurseCall nurseCall = NurseCall.create(5008L, 101L, NurseCallPriority.EMERGENCY);
		setField(nurseCall, "nurseCallId", 9001L);
		nurseCall.changeStatus(NurseCallStatus.IN_PROGRESS, 1L);
		nurseCall.changeStatus(NurseCallStatus.RESOLVED, 1L);
		Mission mission = Mission.create(7003L, 3001L, TaskType.NURSE_CALL, Intent.CALL_NURSE, InputType.TOUCH);
		setField(mission, "missionId", 5008L);
		Session session = Session.create(101L, "TAB-05", 12L);
		setField(session, "sessionId", 3001L);

		when(nurseCallService.updateNurseCallStatus(9001L, NurseCallStatus.RESOLVED, 1L)).thenReturn(nurseCall);
		when(missionService.findMission(5008L)).thenReturn(Optional.of(mission));
		when(sessionService.getSession(3001L)).thenReturn(session);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		doThrow(new RuntimeException("redis down"))
			.when(tabletRuntimeStateStore)
			.update(any(UpdateTabletRuntimeStateCommand.class));

		NurseCallStatusUpdateResponse response = facade.updateNurseCallStatus(
			9001L,
			new NurseCallStatusUpdateRequest("RESOLVED"),
			createStaffPrincipal()
		);

		assertThat(response.nurseCallId()).isEqualTo(9001L);
		assertThat(response.nurseCallStatus()).isEqualTo("RESOLVED");
		verify(realtimePublisher).publishNurseCallEvent(any(NurseCallEvent.class));
	}

	@Test
	@DisplayName("유효하지 않은 변경 상태면 INVALID_STATUS 예외가 발생한다")
	void updateNurseCallStatus_invalidStatus() {
		StaffNurseCallFacade facade = createFacade();

		assertThatThrownBy(() -> facade.updateNurseCallStatus(
			9001L,
			new NurseCallStatusUpdateRequest("DONE"),
			createStaffPrincipal()
		))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(NurseCallErrorCode.INVALID_STATUS));
	}

	private StaffNurseCallFacade createFacade() {
		return new StaffNurseCallFacade(
			nurseCallService,
			new NurseCallConverter(),
			missionService,
			sessionService,
			realtimePublisher,
			tabletRuntimeStateStoreProvider,
			nurseCallRuntimeStateStoreProvider
		);
	}

	private NurseCallListItemContext createContext() {
		return new NurseCallListItemContext(
			9001L,
			5008L,
			101L,
			"김수현",
			12L,
			"501",
			"A",
			NurseCallPriority.EMERGENCY,
			NurseCallStatus.PENDING,
			OffsetDateTime.parse("2026-04-27T10:30:00+09:00"),
			null
		);
	}

	private JwtAuthenticationPrincipal createStaffPrincipal() {
		return new JwtAuthenticationPrincipal(
			"staff01",
			TokenType.STAFF,
			null,
			null,
			null,
			1L,
			"staff01",
			"NURSE",
			null
		);
	}
}
