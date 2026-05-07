package com.armi.project.domain.request.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.CommonErrorCode;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.request.repository.RequestRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class RequestServiceImpl implements RequestService {

	private final RequestRepository requestRepository;

	@Override
	@Transactional(readOnly = true)
	public Request getRequest(Long requestId) {
		return requestRepository.findById(requestId)
			.orElseThrow(() -> new BusinessException(CommonErrorCode.RESOURCE_NOT_FOUND));
	}

	@Override
	@Transactional
	public Request createRequest(Long sessionId, Long patientId) {
		return requestRepository.save(Request.create(sessionId, patientId));
	}

	@Override
	@Transactional
	public Request changeStatus(Request request, RequestStatus status) {
		request.changeStatus(status);
		return requestRepository.save(request);
	}

	@Override
	@Transactional
	public Request failRequest(Request request) {
		return changeStatus(request, RequestStatus.FAILED);
	}

	@Override
	@Transactional(readOnly = true)
	public boolean hasActiveConversationRequest(Long sessionId) {
		return requestRepository.existsBySessionIdAndRequestStatusIn(
			sessionId,
			RequestActivePolicy.activeConversationStatuses()
		);
	}

	@Override
	@Deprecated
	@Transactional(readOnly = true)
	public boolean hasActiveRequestByPatient(Long patientId) {
		return requestRepository.existsByPatientIdAndRequestStatusIn(
			patientId,
			RequestActivePolicy.activeConversationStatuses()
		);
	}
}
