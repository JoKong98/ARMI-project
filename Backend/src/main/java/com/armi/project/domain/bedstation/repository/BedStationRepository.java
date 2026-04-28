package com.armi.project.domain.bedstation.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.bedstation.entity.BedStation;

public interface BedStationRepository extends JpaRepository<BedStation, Long> {
}
