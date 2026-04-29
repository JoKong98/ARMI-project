package com.armi.project.domain.bedstation.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.bedstation.entity.BedStation;

import java.util.Optional;

public interface BedStationRepository extends JpaRepository<BedStation, Long> {

	Optional<BedStation> findByTabletId(String tabletId);
}
