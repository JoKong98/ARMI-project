package com.armi.project.domain.patientmemory.service;

import java.util.List;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.domain.patientmemory.converter.PatientMemoryConverter;
import com.armi.project.domain.patientmemory.dto.request.SavePatientMemoryRequest;
import com.armi.project.domain.patientmemory.entity.PatientMemory;
import com.armi.project.domain.patientmemory.repository.PatientMemoryRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class PatientMemoryServiceImpl implements PatientMemoryService {

	private final PatientMemoryRepository patientMemoryRepository;
	private final PatientMemoryConverter patientMemoryConverter;

	@Override
	@Transactional
	public PatientMemory save(SavePatientMemoryRequest request) {
		PatientMemory memory = patientMemoryConverter.toEntity(request);
		return patientMemoryRepository.save(memory);
	}

	@Override
	@Transactional(readOnly = true)
	public List<PatientMemory> findByDatapointIds(List<UUID> datapointIds) {
		return patientMemoryRepository.findByMemoryIdInAndDeletedAtIsNull(datapointIds);
	}
}
