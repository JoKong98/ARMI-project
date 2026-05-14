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
import com.armi.project.domain.patientmemory.dto.request.SavePatientMemoryRequest;
import com.armi.project.domain.patientmemory.dto.response.PatientMemoryResponse;
import com.armi.project.domain.patientmemory.facade.PatientMemoryFacade;

import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/internal/api/v1/agent/memories")
public class PatientMemoryController {

	private final PatientMemoryFacade patientMemoryFacade;

	@PostMapping
	public ResponseEntity<ApiResponse<PatientMemoryResponse>> saveMemory(
		@RequestBody @Valid SavePatientMemoryRequest request
	) {
		return ResponseEntity
			.status(HttpStatus.CREATED)
			.body(ApiResponse.success(patientMemoryFacade.saveMemory(request)));
	}

	@GetMapping
	public ResponseEntity<ApiResponse<List<PatientMemoryResponse>>> getMemories(
		@RequestParam List<UUID> datapointIds
	) {
		return ResponseEntity.ok(ApiResponse.success(patientMemoryFacade.getMemories(datapointIds)));
	}
}
