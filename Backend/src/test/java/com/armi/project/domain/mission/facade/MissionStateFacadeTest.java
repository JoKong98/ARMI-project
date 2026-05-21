package com.armi.project.domain.mission.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.mission.converter.MissionStateConverter;
import com.armi.project.domain.mission.dto.response.MissionStateResponse;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.exception.MissionErrorCode;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.robot.service.RobotService;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;

@ExtendWith(MockitoExtension.class)
class MissionStateFacadeTest {

	@Mock
	private MissionService missionService;

	@Mock
	private RobotService robotService;

	@Mock
	private ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private MissionRuntimeStateStore missionRuntimeStateStore;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

	@Test
	@DisplayName("미션 실시간 상태를 정상 조회한다")
	void getMissionState_success() {
		Mission mission = createMission(MissionStatus.IN_PROGRESS);
		MissionRuntimeState runtimeState = createRuntimeState();
		TabletRuntimeState tabletRuntimeState = createTabletRuntimeState(false);
		MissionStateFacade facade = createFacade();

		when(missionService.getMission(5001L)).thenReturn(mission);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(runtimeState));
		when(robotService.isRobotAvailable("ROBOT-01")).thenReturn(true);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.of(tabletRuntimeState));

		MissionStateResponse response = facade.getMissionState(5001L, createTabletPrincipal("TAB-05"));

		assertThat(response.missionId()).isEqualTo(5001L);
		assertThat(response.taskType()).isEqualTo("ROBOT_ACTION");
		assertThat(response.missionStatus()).isEqualTo("IN_PROGRESS");
		assertThat(response.taskStatus()).isEqualTo("DELIVERING");
		assertThat(response.stepList()).hasSize(1);
		assertThat(response.robotAvailable()).isTrue();
		assertThat(response.nurseCallEnabled()).isTrue();
		assertThat(response.emergencyStopEnabled()).isTrue();
	}

	@Test
	@DisplayName("태블릿 토큰의 tabletId가 미션 상태의 tabletId와 다르면 접근 거부 예외가 발생한다")
	void getMissionState_accessDenied() {
		Mission mission = createMission(MissionStatus.IN_PROGRESS);
		MissionStateFacade facade = createFacade();

		when(missionService.getMission(5001L)).thenReturn(mission);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.of(createRuntimeState()));

		assertThatThrownBy(() -> facade.getMissionState(5001L, createTabletPrincipal("TAB-99")))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(MissionErrorCode.MISSION_ACCESS_DENIED));
	}

	@Test
	@DisplayName("종료된 미션의 런타임 상태가 없으면 상태 만료 예외가 발생한다")
	void getMissionState_stateExpired() {
		Mission mission = createMission(MissionStatus.COMPLETED);
		MissionStateFacade facade = createFacade();

		when(missionService.getMission(5001L)).thenReturn(mission);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(5001L)).thenReturn(Optional.empty());

		assertThatThrownBy(() -> facade.getMissionState(5001L, createTabletPrincipal("TAB-05")))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(MissionErrorCode.MISSION_STATE_EXPIRED));
	}

	@Test
	@DisplayName("진행 중인 미션의 런타임 상태를 조회할 수 없으면 상태 조회 불가 예외가 발생한다")
	void getMissionState_stateUnavailable() {
		Mission mission = createMission(MissionStatus.IN_PROGRESS);
		MissionStateFacade facade = createFacade();

		when(missionService.getMission(5001L)).thenReturn(mission);
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(null);

		assertThatThrownBy(() -> facade.getMissionState(5001L, createTabletPrincipal("TAB-05")))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(MissionErrorCode.MISSION_STATE_UNAVAILABLE));
	}

	private MissionStateFacade createFacade() {
		return new MissionStateFacade(
			missionService,
			robotService,
			new MissionStateConverter(),
			missionRuntimeStateStoreProvider,
			tabletRuntimeStateStoreProvider
		);
	}

	private Mission createMission(MissionStatus missionStatus) {
		Mission mission = Mission.create(7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		setField(mission, "missionId", 5001L);
		setField(mission, "missionStatus", missionStatus);
		return mission;
	}

	private MissionRuntimeState createRuntimeState() {
		return new MissionRuntimeState(
			5001L,
			7001L,
			3001L,
			101L,
			"TAB-05",
			12L,
			"ROBOT-01",
			Intent.DELIVER_OBJECT,
			MissionStatus.IN_PROGRESS,
			"핸드폰",
			"MOVING",
			70,
			41,
			List.of(Map.of("code", "MOVING", "label", "이동 중", "done", false, "active", true)),
			RobotTaskStatus.DELIVERING,
			"로봇이 요청한 물건을 전달 중입니다.",
			null,
			0,
			null,
			OffsetDateTime.now()
		);
	}

	private TabletRuntimeState createTabletRuntimeState(boolean hasActiveNurseCall) {
		return new TabletRuntimeState(
			"TAB-05",
			101L,
			12L,
			"ROBOT-01",
			3001L,
			5001L,
			null,
			true,
			true,
			hasActiveNurseCall,
			OffsetDateTime.now()
		);
	}

	private JwtAuthenticationPrincipal createTabletPrincipal(String tabletId) {
		return new JwtAuthenticationPrincipal(tabletId, TokenType.TABLET, tabletId, 101L, 12L, null, null, null, null);
	}
}
