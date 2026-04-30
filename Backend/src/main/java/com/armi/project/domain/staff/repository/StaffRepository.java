package com.armi.project.domain.staff.repository;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.staff.entity.Staff;

public interface StaffRepository extends JpaRepository<Staff, Long> {

    Optional<Staff> findByLoginId(String loginId);

    boolean existsByLoginId(String loginId);
}