package com.armi.project.domain.robot.entity;

import java.time.OffsetDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

@Entity
@Getter
@Table(name = "robots")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class Robot {

    @Id
    @Column(name = "robot_id", length = 20)
    private String robotId;

    @Column(name = "serial_number", nullable = false, unique = true, length = 50)
    private String serialNumber;

    @Enumerated(EnumType.STRING)
    @Column(name = "robot_status", nullable = false, length = 20)
    private RobotStatus robotStatus;

    @Column(name = "created_at", nullable = false)
    private OffsetDateTime createdAt;

    @Column(name = "deleted_at")
    private OffsetDateTime deletedAt;

    private Robot(String robotId, String serialNumber) {
        this.robotId = robotId;
        this.serialNumber = serialNumber;
        this.robotStatus = RobotStatus.ACTIVE;
        this.createdAt = OffsetDateTime.now();
    }

    public static Robot create(String robotId, String serialNumber) {
        return new Robot(robotId, serialNumber);
    }

    public void activate() {
        this.robotStatus = RobotStatus.ACTIVE;
    }

    public void markMaintenance() {
        this.robotStatus = RobotStatus.MAINTENANCE;
    }

    public void delete() {
        this.deletedAt = OffsetDateTime.now();
    }
}