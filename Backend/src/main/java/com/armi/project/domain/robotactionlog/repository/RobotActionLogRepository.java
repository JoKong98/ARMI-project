package com.armi.project.domain.robotactionlog.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.robotactionlog.entity.RobotActionLog;

public interface RobotActionLogRepository extends JpaRepository<RobotActionLog, Long> {
}
