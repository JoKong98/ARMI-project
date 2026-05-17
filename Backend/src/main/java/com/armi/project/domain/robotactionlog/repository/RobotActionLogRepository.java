package com.armi.project.domain.robotactionlog.repository;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.robotactionlog.entity.RobotActionLog;

public interface RobotActionLogRepository extends JpaRepository<RobotActionLog, Long> {

	Optional<RobotActionLog> findByControlRequestId(String controlRequestId);

	Optional<RobotActionLog> findTopByMissionIdAndRobotIdIsNotNullOrderByCreatedAtDesc(Long missionId);
}
