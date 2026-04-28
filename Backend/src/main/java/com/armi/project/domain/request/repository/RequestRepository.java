package com.armi.project.domain.request.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.request.entity.Request;

public interface RequestRepository extends JpaRepository<Request, Long> {
}
