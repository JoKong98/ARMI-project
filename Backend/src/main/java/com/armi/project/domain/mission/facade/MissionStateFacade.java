package com.armi.project.domain.mission.facade;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.mission.converter.MissionStateConverter;
import com.armi.project.domain.mission.dto.response.MissionStateResponse;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.exception.MissionErrorCode;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.robot.service.RobotService;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class MissionStateFacade {

	private final MissionService missionService;
	private final RobotService robotService;
	private final MissionStateConverter missionStateConverter;
	private final ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	public MissionStateResponse getMissionState(Long missionId, JwtAuthenticationPrincipal principal) {
		Mission mission = missionService.getMission(missionId);
		MissionRuntimeState runtimeState = findRuntimeState(mission);

		validateMissionAccess(runtimeState, principal);

		boolean robotAvailable = isRobotAvailable(mission, runtimeState);
		boolean nurseCallEnabled = isNurseCallEnabled(runtimeState.tabletId());
		boolean emergencyStopEnabled = isEmergencyStopEnabled(mission, runtimeState.taskStatus());

		return missionStateConverter.toResponse(
			mission,
			runtimeState,
			robotAvailable,
			nurseCallEnabled,
			emergencyStopEnabled
		);
	}

	private MissionRuntimeState findRuntimeState(Mission mission) {
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			throwStateException(mission);
		}
		return store.findByMissionId(mission.getMissionId())
			.orElseThrow(() -> createStateException(mission));
	}

	private void validateMissionAccess(MissionRuntimeState runtimeState, JwtAuthenticationPrincipal principal) {
		if (principal == null || principal.tokenType() != TokenType.TABLET) {
			throw new BusinessException(MissionErrorCode.MISSION_ACCESS_DENIED);
		}
		if (principal.tabletId() == null || !principal.tabletId().equals(runtimeState.tabletId())) {
			throw new BusinessException(MissionErrorCode.MISSION_ACCESS_DENIED);
		}
	}

	private boolean isRobotAvailable(Mission mission, MissionRuntimeState runtimeState) {
		if (mission.getTaskType() != TaskType.ROBOT_ACTION || runtimeState.robotId() == null) {
			return false;
		}
		return robotService.isRobotAvailable(runtimeState.robotId());
	}

	private boolean isNurseCallEnabled(String tabletId) {
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null || tabletId == null) {
			return true;
		}
		return store.findByTabletId(tabletId)
			.map(TabletRuntimeState::hasActiveNurseCall)
			.map(hasActiveNurseCall -> !hasActiveNurseCall)
			.orElse(true);
	}

	private boolean isEmergencyStopEnabled(Mission mission, RobotTaskStatus taskStatus) {
		if (mission.getTaskType() != TaskType.ROBOT_ACTION || mission.getMissionStatus() != MissionStatus.IN_PROGRESS) {
			return false;
		}
		return taskStatus != RobotTaskStatus.COMPLETED
			&& taskStatus != RobotTaskStatus.FAILED
			&& taskStatus != RobotTaskStatus.CANCELED
			&& taskStatus != RobotTaskStatus.SAFETY_STOP;
	}

	private void throwStateException(Mission mission) {
		throw createStateException(mission);
	}

	private BusinessException createStateException(Mission mission) {
		if (mission.getMissionStatus().isTerminal()) {
			return new BusinessException(MissionErrorCode.MISSION_STATE_EXPIRED);
		}
		return new BusinessException(MissionErrorCode.MISSION_STATE_UNAVAILABLE);
	}
}
