package com.armi.project.domain.patient.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.patient.entity.Patient;

public interface PatientRepository extends JpaRepository<Patient, Long> {
}