package com.armi.project.domain.mission.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.mission.entity.Mission;

public interface MissionRepository extends JpaRepository<Mission, Long> {
}
