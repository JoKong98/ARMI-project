package com.armi.project.domain.staff.entity;

import java.time.OffsetDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

@Entity
@Getter
@Table(name = "staff")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class Staff {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "staff_id")
    private Long staffId;

    @Column(name = "login_id", nullable = false, unique = true, length = 50)
    private String loginId;

    @Column(nullable = false, length = 50)
    private String name;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private StaffRole role;

    @Column(length = 50)
    private String department;

    @Column(name = "password_hash", nullable = false, length = 255)
    private String passwordHash;

    @Column(name = "created_at", nullable = false)
    private OffsetDateTime createdAt;

    private Staff(
            String loginId,
            String name,
            StaffRole role,
            String department,
            String passwordHash
    ) {
        this.loginId = loginId;
        this.name = name;
        this.role = role;
        this.department = department;
        this.passwordHash = passwordHash;
        this.createdAt = OffsetDateTime.now();
    }

    public static Staff create(
            String loginId,
            String name,
            StaffRole role,
            String department,
            String passwordHash
    ) {
        return new Staff(
                loginId,
                name,
                role,
                department,
                passwordHash
        );
    }

    public void changePasswordHash(String passwordHash) {
        this.passwordHash = passwordHash;
    }

    public void changeDepartment(String department) {
        this.department = department;
    }

    public boolean isNurse() {
        return role == StaffRole.NURSE;
    }

    public boolean isAdmin() {
        return role == StaffRole.ADMIN;
    }
}