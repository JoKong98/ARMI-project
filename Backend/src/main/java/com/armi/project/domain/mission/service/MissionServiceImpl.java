package com.armi.project.domain.mission.service;

import java.util.Optional;
import java.util.Set;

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

	private static final Set<MissionStatus> ACTIVE_STATUSES = Set.of(
		MissionStatus.RECEIVED,
		MissionStatus.AI_PROCESSING,
		MissionStatus.READY,
		MissionStatus.IN_PROGRESS
	);

	private final MissionRepository missionRepository;

	@Override
	@Transactional
	public Mission createMission(Long requestId, Long sessionId, TaskType taskType, Intent intent, InputType inputType) {
		return missionRepository.save(Mission.create(requestId, sessionId, taskType, intent, inputType));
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
	@Transactional(readOnly = true)
	public boolean hasActiveMission(Long sessionId) {
		return missionRepository.existsBySessionIdAndMissionStatusIn(sessionId, ACTIVE_STATUSES);
	}
}
