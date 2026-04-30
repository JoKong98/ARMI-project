package com.armi.project.domain.nursecall.repository;

import java.util.Set;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;

public interface NurseCallRepository extends JpaRepository<NurseCall, Long> {

	boolean existsByPatientIdAndNurseCallStatusIn(Long patientId, Set<NurseCallStatus> statuses);
}
