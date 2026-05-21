package com.armi.project.domain.mission.service;

import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.exception.MissionErrorCode;
import com.armi.project.domain.mission.repository.MissionRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class MissionServiceImpl implements MissionService {

	private final MissionRepository missionRepository;

	@Override
	@Transactional
	public Mission createMission(Long requestId, Long sessionId, TaskType taskType, Intent intent, InputType inputType) {
		return missionRepository.save(Mission.create(requestId, sessionId, taskType, intent, inputType));
	}

	@Override
	@Transactional
	public Mission createAgentPlanMission(Long requestId, Long sessionId, InputType inputType) {
		return createMission(requestId, sessionId, TaskType.UNKNOWN, Intent.UNKNOWN, inputType);
	}

	@Override
	@Transactional
	public Mission changeStatus(Mission mission, MissionStatus status) {
		mission.changeStatus(status);
		return missionRepository.save(mission);
	}

	@Override
	@Transactional
	public Mission failMission(Mission mission, String reason) {
		mission.fail(reason);
		return missionRepository.save(mission);
	}

	@Override
	@Transactional
	public Mission cancelMission(Mission mission, String reason) {
		mission.cancel(reason);
		return missionRepository.save(mission);
	}

	@Override
	@Transactional(readOnly = true)
	public Mission getMission(Long missionId) {
		return missionRepository.findById(missionId)
			.orElseThrow(() -> new BusinessException(MissionErrorCode.MISSION_NOT_FOUND));
	}

	@Override
	@Transactional(readOnly = true)
	public Optional<Mission> findMission(Long missionId) {
		return missionRepository.findById(missionId);
	}

	@Override
	@Transactional
	public Mission markReady(Long missionId) {
		Mission mission = getMission(missionId);
		mission.changeStatus(MissionStatus.AI_PROCESSING);
		mission.changeStatus(MissionStatus.READY);
		return missionRepository.save(mission);
	}

	@Override
	@Transactional
	public Mission markInProgress(Long missionId) {
		Mission mission = getMission(missionId);
		mission.changeStatus(MissionStatus.IN_PROGRESS);
		return missionRepository.save(mission);
	}

	@Override
	@Transactional
	public Mission cancelMission(Long missionId, String failReason) {
		Mission mission = getMission(missionId);
		mission.cancel(failReason);
		return missionRepository.save(mission);
	}

	@Override
	@Transactional(readOnly = true)
	public Optional<Mission> findLatestInProgressMission(Long sessionId) {
		return missionRepository.findTopBySessionIdAndMissionStatusOrderByUpdatedAtDesc(
			sessionId,
			MissionStatus.IN_PROGRESS
		);
	}

	@Override
	@Transactional(readOnly = true)
	public boolean hasActiveDeliveryMission(Long sessionId) {
		return missionRepository.existsBySessionIdAndTaskTypeAndIntentAndMissionStatusIn(
			sessionId,
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			MissionActivePolicy.activeMissionStatuses()
		);
	}

	@Override
	@Deprecated
	@Transactional(readOnly = true)
	public boolean hasActiveMission(Long sessionId) {
		return missionRepository.existsBySessionIdAndMissionStatusIn(
			sessionId,
			MissionActivePolicy.activeMissionStatuses()
		);
	}

	@Override
	@Transactional(readOnly = true)
	public Optional<Mission> findLatestByRequestId(Long requestId) {
		return missionRepository.findTopByRequestIdOrderByUpdatedAtDesc(requestId);
	}

	@Override
	@Transactional(readOnly = true)
	public Optional<Mission> findLatestActiveMission(Long sessionId) {
		return missionRepository.findTopBySessionIdAndMissionStatusInOrderByUpdatedAtDesc(
			sessionId,
			MissionActivePolicy.activeMissionStatuses()
		);
	}
}
