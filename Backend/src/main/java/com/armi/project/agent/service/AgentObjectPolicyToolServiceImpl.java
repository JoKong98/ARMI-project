package com.armi.project.agent.service;

import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.agent.dto.request.AgentObjectPolicyToolRequest;
import com.armi.project.agent.dto.response.AgentObjectPolicyToolResponse;
import com.armi.project.agent.dto.response.AgentObjectPolicyToolResponse.AgentObjectPolicyData;
import com.armi.project.agent.exception.AgentToolErrorCode;
import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.prohibiteditem.entity.ProhibitedItem;
import com.armi.project.domain.prohibiteditem.entity.ProhibitedItemStatus;
import com.armi.project.domain.prohibiteditem.repository.ProhibitedItemRepository;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.exception.SessionErrorCode;
import com.armi.project.domain.session.repository.SessionRepository;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Slf4j
@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class AgentObjectPolicyToolServiceImpl implements AgentObjectPolicyToolService {

	private static final String POLICY_BLOCKED = "BLOCKED";
	private static final String POLICY_NOT_BLOCKED = "NOT_BLOCKED";
	private static final String POLICY_UNKNOWN = "UNKNOWN";

	private final ProhibitedItemRepository prohibitedItemRepository;
	private final SessionRepository sessionRepository;

	@Override
	public AgentObjectPolicyToolResponse getObjectPolicy(AgentObjectPolicyToolRequest request) {
		validateRequest(request);
		validateSessionAccess(request);
		String normalized = normalizeCandidateObject(request.candidateObject());
		log.info("Object policy check. requestId={}, tabletId={}, candidateObject={}",
			request.requestId(), request.tabletId(), normalized);
		AgentObjectPolicyData data = findProhibitedItemPolicy(request.requestId(), normalized);
		log.info("Object policy result. requestId={}, candidateObject={}, policy={}, handoverAllowed={}",
			request.requestId(), normalized, data.policy(), data.handoverAllowed());
		return AgentObjectPolicyToolResponse.success(data);
	}

	private void validateRequest(AgentObjectPolicyToolRequest request) {
		if (request == null
			|| request.requestId() == null
			|| request.sessionId() == null
			|| request.tabletId() == null
			|| request.tabletId().isBlank()
			|| request.patientId() == null
			|| request.candidateObject() == null) {
			throw new BusinessException(AgentToolErrorCode.INVALID_OBJECT_POLICY_REQUEST);
		}
	}

	private void validateSessionAccess(AgentObjectPolicyToolRequest request) {
		Session session = sessionRepository.findById(request.sessionId())
			.orElseThrow(() -> new BusinessException(SessionErrorCode.SESSION_NOT_FOUND));
		if (!request.patientId().equals(session.getPatientId())
			|| !request.tabletId().equals(session.getTabletId())) {
			throw new BusinessException(AgentToolErrorCode.OBJECT_POLICY_ACCESS_DENIED);
		}
	}

	private String normalizeCandidateObject(String candidateObject) {
		String normalized = candidateObject.strip();
		if (normalized.isBlank()) {
			throw new BusinessException(AgentToolErrorCode.EMPTY_CANDIDATE_OBJECT);
		}
		return normalized;
	}

	private AgentObjectPolicyData findProhibitedItemPolicy(Long requestId, String normalized) {
		try {
			return prohibitedItemRepository
				.findByItemNameAndProhibitedItemStatus(normalized, ProhibitedItemStatus.ACTIVE)
				.map(item -> blockedPolicy(requestId, normalized, item))
				.orElseGet(() -> notBlockedPolicy(requestId, normalized));
		} catch (DataAccessException e) {
			throw new BusinessException(AgentToolErrorCode.OBJECT_POLICY_UNAVAILABLE);
		}
	}

	private AgentObjectPolicyData blockedPolicy(Long requestId, String candidateObject, ProhibitedItem item) {
		return new AgentObjectPolicyData(
			requestId,
			candidateObject,
			POLICY_BLOCKED,
			false,
			item.getProhibitedItemId(),
			item.getItemName(),
			item.getCategory().name(),
			item.getReason()
		);
	}

	private AgentObjectPolicyData notBlockedPolicy(Long requestId, String candidateObject) {
		return new AgentObjectPolicyData(
			requestId,
			candidateObject,
			POLICY_NOT_BLOCKED,
			true,
			null,
			null,
			null,
			null
		);
	}
}
