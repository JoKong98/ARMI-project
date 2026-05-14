package com.armi.project.domain.patientmemory.controller;

import java.util.List;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.domain.patientmemory.converter.PatientMemoryConverter;
import com.armi.project.domain.patientmemory.dto.request.SavePatientMemoryRequest;
import com.armi.project.domain.patientmemory.dto.response.PatientMemoryResponse;
import com.armi.project.domain.patientmemory.entity.PatientMemory;
import com.armi.project.domain.patientmemory.service.PatientMemoryService;

import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/internal/api/v1/agent/memories")
public class PatientMemoryController {

	private final PatientMemoryService patientMemoryService;
	private final PatientMemoryConverter patientMemoryConverter;

	@PostMapping
	public ResponseEntity<ApiResponse<PatientMemoryResponse>> saveMemory(
		@RequestBody @Valid SavePatientMemoryRequest request
	) {
		PatientMemory memory = patientMemoryService.save(request);
		return ResponseEntity
			.status(HttpStatus.CREATED)
			.body(ApiResponse.success(patientMemoryConverter.toResponse(memory)));
	}

	@GetMapping
	public ResponseEntity<ApiResponse<List<PatientMemoryResponse>>> getMemories(
		@RequestParam List<UUID> datapointIds
	) {
		List<PatientMemory> memories = patientMemoryService.findByDatapointIds(datapointIds);
		return ResponseEntity.ok(ApiResponse.success(patientMemoryConverter.toResponseList(memories)));
	}
}
