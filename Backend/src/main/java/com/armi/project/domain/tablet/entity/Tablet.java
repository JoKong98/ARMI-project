package com.armi.project.domain.tablet.entity;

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
@Table(name = "tablets")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class Tablet {

    @Id
    @Column(name = "tablet_id", length = 20)
    private String tabletId;

    @Column(name = "hardware_id", nullable = false, unique = true, length = 20)
    private String hardwareId;

    @Enumerated(EnumType.STRING)
    @Column(name = "tablet_status", nullable = false, length = 20)
    private TabletStatus tabletStatus;

    @Column(name = "created_at", nullable = false)
    private OffsetDateTime createdAt;

    @Column(name = "deleted_at")
    private OffsetDateTime deletedAt;

    private Tablet(String tabletId, String hardwareId) {
        this.tabletId = tabletId;
        this.hardwareId = hardwareId;
        this.tabletStatus = TabletStatus.ACTIVE;
        this.createdAt = OffsetDateTime.now();
    }

    public static Tablet create(String tabletId, String hardwareId) {
        return new Tablet(tabletId, hardwareId);
    }

    public void markBroken() {
        this.tabletStatus = TabletStatus.BROKEN;
    }

    public void markLost() {
        this.tabletStatus = TabletStatus.LOST;
    }

    public void activate() {
        this.tabletStatus = TabletStatus.ACTIVE;
    }

    public void delete() {
        this.deletedAt = OffsetDateTime.now();
    }
}