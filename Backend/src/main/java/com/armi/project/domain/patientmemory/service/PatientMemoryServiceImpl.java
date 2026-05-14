package com.armi.project.domain.patientmemory.service;

import java.util.List;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.domain.patientmemory.entity.PatientMemory;
import com.armi.project.domain.patientmemory.repository.PatientMemoryRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class PatientMemoryServiceImpl implements PatientMemoryService {

	private final PatientMemoryRepository patientMemoryRepository;

	@Override
	@Transactional
	public PatientMemory save(PatientMemory memory) {
		return patientMemoryRepository.save(memory);
	}

	@Override
	@Transactional(readOnly = true)
	public List<PatientMemory> findByDatapointIds(List<UUID> datapointIds) {
		return patientMemoryRepository.findByMemoryIdInAndDeletedAtIsNull(datapointIds);
	}
}
