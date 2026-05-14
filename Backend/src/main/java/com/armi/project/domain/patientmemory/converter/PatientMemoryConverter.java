package com.armi.project.domain.patientmemory.converter;

import java.util.Arrays;
import java.util.List;

import org.springframework.stereotype.Component;

import com.armi.project.domain.patientmemory.dto.request.SavePatientMemoryRequest;
import com.armi.project.domain.patientmemory.dto.response.PatientMemoryResponse;
import com.armi.project.domain.patientmemory.entity.PatientMemory;

@Component
public class PatientMemoryConverter {

	public PatientMemory toEntity(SavePatientMemoryRequest request) {
		return PatientMemory.create(
			request.datapointId(),
			request.patientId(),
			request.sessionId(),
			request.tabletId(),
			request.bedStationId(),
			request.sessionStartedAt(),
			request.sessionEndedAt(),
			request.memoryCategory(),
			request.memoryType(),
			request.content(),
			request.chunkText(),
			request.evidenceSnippet(),
			request.sourceRequestIds().toArray(Long[]::new),
			request.sourceChatMessageIds().toArray(Long[]::new),
			request.importance(),
			request.confidence(),
			request.embeddingModel()
		);
	}

	public PatientMemoryResponse toResponse(PatientMemory memory) {
		return new PatientMemoryResponse(
			memory.getMemoryId(),
			memory.getPatientId(),
			memory.getSessionId(),
			memory.getMemoryCategory(),
			memory.getMemoryType(),
			memory.getContent(),
			memory.getEvidenceSnippet(),
			memory.getImportance(),
			memory.getConfidence(),
			memory.getSessionStartedAt(),
			Arrays.asList(memory.getSourceRequestIds()),
			Arrays.asList(memory.getSourceChatMessageIds()),
			memory.getCreatedAt()
		);
	}

	public List<PatientMemoryResponse> toResponseList(List<PatientMemory> memories) {
		return memories.stream()
			.map(this::toResponse)
			.toList();
	}
}
