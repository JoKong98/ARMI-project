package com.armi.project.domain.nursecall.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.nursecall.entity.NurseCall;

public interface NurseCallRepository extends JpaRepository<NurseCall, Long> {
}
