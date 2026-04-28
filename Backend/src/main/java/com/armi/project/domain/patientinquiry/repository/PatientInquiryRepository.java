package com.armi.project.domain.patientinquiry.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.patientinquiry.entity.PatientInquiry;

public interface PatientInquiryRepository extends JpaRepository<PatientInquiry, Long> {
}
