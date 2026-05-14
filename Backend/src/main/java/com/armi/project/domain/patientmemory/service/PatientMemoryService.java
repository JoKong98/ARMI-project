package com.armi.project.domain.patientmemory.service;

import java.util.List;
import java.util.UUID;

import com.armi.project.domain.patientmemory.dto.request.SavePatientMemoryRequest;
import com.armi.project.domain.patientmemory.entity.PatientMemory;

public interface PatientMemoryService {

	/**
	 * 환자 기억을 저장합니다.
	 *
	 * @param request memory-worker로부터 전달받은 기억 저장 요청
	 * @return 저장된 PatientMemory 엔티티
	 */
	PatientMemory save(SavePatientMemoryRequest request);

	/**
	 * 벡터 데이터포인트 ID 목록으로 환자 기억을 조회합니다.
	 *
	 * @param datapointIds 조회할 Vertex AI 벡터 데이터포인트 ID 목록
	 * @return 조회된 PatientMemory 목록
	 */
	List<PatientMemory> findByDatapointIds(List<UUID> datapointIds);
}
