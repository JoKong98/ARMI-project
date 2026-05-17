package com.armi.project.domain.mission.repository;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
import java.util.Set;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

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

	@Query("SELECT s.tabletId FROM Mission m JOIN com.armi.project.domain.session.entity.Session s ON m.sessionId = s.sessionId WHERE m.missionId = :missionId")
	Optional<String> findSessionTabletIdByMissionId(@Param("missionId") Long missionId);

	@Query("""
		SELECT m
		FROM Mission m
		WHERE m.taskType = :taskType
		  AND m.intent IN :intents
		  AND m.missionStatus IN :statuses
		  AND EXISTS (
		      SELECT 1
		      FROM RobotActionLog r
		      WHERE r.missionId = m.missionId
		        AND r.robotId = :robotId
		  )
		ORDER BY m.updatedAt DESC
		""")
	List<Mission> findActiveRobotMissionsByRobotId(
		@Param("robotId") String robotId,
		@Param("taskType") TaskType taskType,
		@Param("intents") Set<Intent> intents,
		@Param("statuses") Set<MissionStatus> statuses
	);

	@Query("""
		SELECT DISTINCT m
		FROM Mission m
		JOIN RobotActionLog r ON r.missionId = m.missionId
		WHERE m.taskType = :taskType
		  AND m.intent IN :intents
		  AND m.missionStatus IN :statuses
		  AND r.robotId IS NOT NULL
		  AND r.createdAt <= :threshold
		ORDER BY m.updatedAt ASC
		""")
	List<Mission> findTimedOutRobotMissionCandidates(
		@Param("threshold") OffsetDateTime threshold,
		@Param("taskType") TaskType taskType,
		@Param("intents") Set<Intent> intents,
		@Param("statuses") Set<MissionStatus> statuses
	);

	@Modifying(clearAutomatically = true, flushAutomatically = true)
	@Query("""
		UPDATE Mission m
		SET m.missionStatus = :failedStatus,
		    m.failReason = :failReason,
		    m.updatedAt = :updatedAt
		WHERE m.missionId = :missionId
		  AND m.taskType = :taskType
		  AND m.intent IN :intents
		  AND m.missionStatus IN :statuses
		""")
	int failActiveRobotMission(
		@Param("missionId") Long missionId,
		@Param("taskType") TaskType taskType,
		@Param("intents") Set<Intent> intents,
		@Param("statuses") Set<MissionStatus> statuses,
		@Param("failedStatus") MissionStatus failedStatus,
		@Param("failReason") String failReason,
		@Param("updatedAt") OffsetDateTime updatedAt
	);

}
