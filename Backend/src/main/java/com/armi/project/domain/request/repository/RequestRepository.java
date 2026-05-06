package com.armi.project.domain.request.repository;

import java.util.Collection;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;

public interface RequestRepository extends JpaRepository<Request, Long> {

	boolean existsByPatientIdAndRequestStatusIn(Long patientId, Collection<RequestStatus> statuses);

	boolean existsBySessionIdAndRequestStatusIn(Long sessionId, Collection<RequestStatus> statuses);
}
