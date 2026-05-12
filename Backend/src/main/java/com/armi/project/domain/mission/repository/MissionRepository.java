package com.armi.project.domain.mission.repository;

import java.util.Optional;
import java.util.Set;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;

public interface MissionRepository extends JpaRepository<Mission, Long> {

	boolean existsBySessionIdAndMissionStatusIn(Long sessionId, Set<MissionStatus> statuses);

	boolean existsBySessionIdAndTaskTypeAndIntentAndMissionStatusIn(
		Long sessionId,
		TaskType taskType,
		Intent intent,
		Set<MissionStatus> statuses
	);

	Optional<Mission> findTopBySessionIdAndMissionStatusInOrderByUpdatedAtDesc(
		Long sessionId,
		Set<MissionStatus> statuses
	);

	Optional<Mission> findTopBySessionIdAndMissionStatusOrderByUpdatedAtDesc(
		Long sessionId,
		MissionStatus missionStatus
	);

	Optional<Mission> findTopByRequestIdOrderByUpdatedAtDesc(Long requestId);

	@org.springframework.data.jpa.repository.Query("SELECT s.tabletId FROM Mission m JOIN com.armi.project.domain.session.entity.Session s ON m.sessionId = s.sessionId WHERE m.missionId = :missionId")
	Optional<String> findSessionTabletIdByMissionId(@org.springframework.data.repository.query.Param("missionId") Long missionId);

}
