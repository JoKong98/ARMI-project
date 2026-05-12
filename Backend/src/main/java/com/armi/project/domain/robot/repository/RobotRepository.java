package com.armi.project.domain.robot.repository;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.robot.entity.Robot;

public interface RobotRepository extends JpaRepository<Robot, String> {

    Optional<Robot> findBySerialNumber(String serialNumber);

    boolean existsBySerialNumber(String serialNumber);
}