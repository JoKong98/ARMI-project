package com.armi.project.domain.tablet.repository;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.tablet.entity.Tablet;

public interface TabletRepository extends JpaRepository<Tablet, String> {

    Optional<Tablet> findByHardwareId(String hardwareId);

    boolean existsByHardwareId(String hardwareId);
}