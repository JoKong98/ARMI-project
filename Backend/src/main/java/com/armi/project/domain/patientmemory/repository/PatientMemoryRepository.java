package com.armi.project.domain.patientmemory.repository;

import java.util.List;
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.patientmemory.entity.PatientMemory;

public interface PatientMemoryRepository extends JpaRepository<PatientMemory, UUID> {

	List<PatientMemory> findByMemoryIdInAndDeletedAtIsNull(List<UUID> memoryIds);
}
