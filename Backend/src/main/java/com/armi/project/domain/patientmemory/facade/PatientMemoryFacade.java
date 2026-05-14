package com.armi.project.domain.patientmemory.facade;

import java.util.List;
import java.util.UUID;

import org.springframework.stereotype.Component;

import com.armi.project.domain.patientmemory.converter.PatientMemoryConverter;
import com.armi.project.domain.patientmemory.dto.request.SavePatientMemoryRequest;
import com.armi.project.domain.patientmemory.dto.response.PatientMemoryResponse;
import com.armi.project.domain.patientmemory.entity.PatientMemory;
import com.armi.project.domain.patientmemory.service.PatientMemoryService;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class PatientMemoryFacade {

	private final PatientMemoryService patientMemoryService;
	private final PatientMemoryConverter patientMemoryConverter;

	public PatientMemoryResponse saveMemory(SavePatientMemoryRequest request) {
		PatientMemory memory = patientMemoryConverter.toEntity(request);
		PatientMemory saved = patientMemoryService.save(memory);
		return patientMemoryConverter.toResponse(saved);
	}

	public List<PatientMemoryResponse> getMemories(List<UUID> datapointIds) {
		List<PatientMemory> memories = patientMemoryService.findByDatapointIds(datapointIds);
		return patientMemoryConverter.toResponseList(memories);
	}
}
