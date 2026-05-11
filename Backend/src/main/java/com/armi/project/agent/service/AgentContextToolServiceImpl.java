package com.armi.project.agent.service;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Optional;
import java.util.Set;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.agent.dto.request.AgentContextToolRequest;
import com.armi.project.agent.dto.response.AgentContextToolResponse;
import com.armi.project.agent.dto.response.AgentContextToolResponse.ActiveMissionContext;
import com.armi.project.agent.dto.response.AgentContextToolResponse.ActiveNurseCallContext;
import com.armi.project.agent.dto.response.AgentContextToolResponse.AgentContextToolData;
import com.armi.project.agent.dto.response.AgentContextToolResponse.ConversationMessage;
import com.armi.project.agent.dto.response.AgentContextToolResponse.TabletRuntimeContext;
import com.armi.project.agent.exception.AgentToolErrorCode;
import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.NurseCallRuntimeState;
import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.NurseCallRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;
import com.armi.project.domain.patient.exception.PatientErrorCode;
import com.armi.project.domain.patient.repository.PatientRepository;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.exception.SessionErrorCode;
import com.armi.project.domain.session.repository.SessionRepository;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Slf4j
@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class AgentContextToolServiceImpl implements AgentContextToolService {

	private static final int DEFAULT_CONTEXT_WINDOW_SIZE = 5;
	private static final int MAX_CONTEXT_WINDOW_SIZE = 10;
	private static final Set<MissionStatus> ACTIVE_MISSION_STATUSES = Set.of(
		MissionStatus.RECEIVED,
		MissionStatus.AI_PROCESSING,
		MissionStatus.READY,
		MissionStatus.IN_PROGRESS
	);
	private static final Set<NurseCallStatus> ACTIVE_NURSE_CALL_STATUSES = Set.of(
		NurseCallStatus.PENDING,
		NurseCallStatus.IN_PROGRESS
	);

	private final SessionRepository sessionRepository;
	private final PatientRepository patientRepository;
	private final ChatMessageRepository chatMessageRepository;
	private final MissionRepository missionRepository;
	private final NurseCallRepository nurseCallRepository;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;
	private final ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;
	private final ObjectProvider<NurseCallRuntimeStateStore> nurseCallRuntimeStateStoreProvider;

	@Override
	public AgentContextToolResponse getContext(AgentContextToolRequest request) {
		validateContextToolRequest(request);
		Session session = sessionRepository.findById(request.sessionId())
			.orElseThrow(() -> new BusinessException(SessionErrorCode.SESSION_NOT_FOUND));
		validateContextAccess(request, session);
		if (!patientRepository.existsById(request.patientId())) {
			throw new BusinessException(PatientErrorCode.PATIENT_NOT_FOUND);
		}
		log.info("Context tool request. requestId={}, sessionId={}, tabletId={}, patientId={}",
			request.requestId(), request.sessionId(), request.tabletId(), request.patientId());

		TabletRuntimeState tabletRuntimeState = getTabletRuntimeState(request.tabletId()).orElse(null);
		List<ConversationMessage> conversationHistory = getConversationHistory(request);
		ActiveMissionContext activeMission = getActiveMissionContext(request, tabletRuntimeState);
		ActiveNurseCallContext activeNurseCall = getActiveNurseCallContext(request, tabletRuntimeState);
		TabletRuntimeContext tabletRuntime = getTabletRuntimeContext(request, tabletRuntimeState);

		log.info("Context tool result. requestId={}, conversationCount={}, hasActiveMission={}, hasActiveNurseCall={}",
			request.requestId(), conversationHistory.size(),
			activeMission != null && activeMission.hasActiveMission(),
			activeNurseCall != null && activeNurseCall.hasActiveNurseCall());
		return AgentContextToolResponse.success(new AgentContextToolData(
			request.requestId(),
			request.sessionId(),
			request.tabletId(),
			request.patientId(),
			conversationHistory,
			activeMission,
			activeNurseCall,
			tabletRuntime
		));
	}

	private void validateContextToolRequest(AgentContextToolRequest request) {
		if (request == null
			|| request.requestId() == null
			|| request.sessionId() == null
			|| request.tabletId() == null
			|| request.tabletId().isBlank()
			|| request.patientId() == null) {
			throw new BusinessException(AgentToolErrorCode.INVALID_CONTEXT_REQUEST);
		}
		if (request.contextWindowSize() != null
			&& (request.contextWindowSize() < 1 || request.contextWindowSize() > MAX_CONTEXT_WINDOW_SIZE)) {
			throw new BusinessException(AgentToolErrorCode.INVALID_CONTEXT_REQUEST);
		}
	}

	private void validateContextAccess(AgentContextToolRequest request, Session session) {
		if (!request.patientId().equals(session.getPatientId()) || !request.tabletId().equals(session.getTabletId())) {
			throw new BusinessException(AgentToolErrorCode.CONTEXT_ACCESS_DENIED);
		}
	}

	private List<ConversationMessage> getConversationHistory(AgentContextToolRequest request) {
		if (!isIncluded(request.includeConversationHistory())) {
			return List.of();
		}
		List<ChatMessage> messages = chatMessageRepository.findCompletedContextMessages(
			request.sessionId(),
			request.requestId(),
			PageRequest.of(0, resolveContextWindowSize(request.contextWindowSize()))
		);
		List<ChatMessage> orderedMessages = new ArrayList<>(messages);
		Collections.reverse(orderedMessages);

		List<ConversationMessage> conversationHistory = new ArrayList<>();
		for (ChatMessage message : orderedMessages) {
			conversationHistory.add(new ConversationMessage("USER", message.getUserText(), message.getCreatedAt()));
			if (message.getAiResponseText() != null && message.getRespondedAt() != null) {
				conversationHistory.add(
					new ConversationMessage("AI", message.getAiResponseText(), message.getRespondedAt())
				);
			}
		}
		return conversationHistory;
	}

	private TabletRuntimeContext getTabletRuntimeContext(
		AgentContextToolRequest request,
		TabletRuntimeState tabletRuntimeState
	) {
		if (!isIncluded(request.includeTabletRuntime()) || tabletRuntimeState == null) {
			return TabletRuntimeContext.empty();
		}
		return new TabletRuntimeContext(
			tabletRuntimeState.hasActiveSession(),
			tabletRuntimeState.hasActiveMission(),
			tabletRuntimeState.hasActiveNurseCall(),
			tabletRuntimeState.robotId(),
			tabletRuntimeState.bedStationId(),
			tabletRuntimeState.updatedAt()
		);
	}

	private ActiveMissionContext getActiveMissionContext(
		AgentContextToolRequest request,
		TabletRuntimeState tabletRuntimeState
	) {
		if (!isIncluded(request.includeActiveMission())) {
			return ActiveMissionContext.empty();
		}
		Optional<MissionRuntimeState> runtimeState = getActiveMissionRuntimeState(tabletRuntimeState);
		if (runtimeState.isPresent()) {
			return toActiveMissionContext(
				runtimeState.get(),
				missionRepository.findById(runtimeState.get().missionId()).orElse(null)
			);
		}
		return missionRepository
			.findTopBySessionIdAndMissionStatusInOrderByUpdatedAtDesc(request.sessionId(), ACTIVE_MISSION_STATUSES)
			.map(this::toActiveMissionContext)
			.orElseGet(ActiveMissionContext::empty);
	}

	private ActiveNurseCallContext getActiveNurseCallContext(
		AgentContextToolRequest request,
		TabletRuntimeState tabletRuntimeState
	) {
		if (!isIncluded(request.includeActiveNurseCall())) {
			return ActiveNurseCallContext.empty();
		}
		Optional<NurseCallRuntimeState> runtimeState = getActiveNurseCallRuntimeState(tabletRuntimeState);
		if (runtimeState.isPresent()) {
			return toActiveNurseCallContext(runtimeState.get());
		}
		return nurseCallRepository
			.findTopByPatientIdAndNurseCallStatusInOrderByCreatedAtDesc(
				request.patientId(),
				ACTIVE_NURSE_CALL_STATUSES
			)
			.map(this::toActiveNurseCallContext)
			.orElseGet(ActiveNurseCallContext::empty);
	}

	private Optional<TabletRuntimeState> getTabletRuntimeState(String tabletId) {
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return Optional.empty();
		}
		return store.findByTabletId(tabletId);
	}

	private Optional<MissionRuntimeState> getActiveMissionRuntimeState(TabletRuntimeState tabletRuntimeState) {
		if (tabletRuntimeState == null || tabletRuntimeState.missionId() == null) {
			return Optional.empty();
		}
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return Optional.empty();
		}
		return store.findByMissionId(tabletRuntimeState.missionId());
	}

	private Optional<NurseCallRuntimeState> getActiveNurseCallRuntimeState(TabletRuntimeState tabletRuntimeState) {
		if (tabletRuntimeState == null || tabletRuntimeState.nurseCallId() == null) {
			return Optional.empty();
		}
		NurseCallRuntimeStateStore store = nurseCallRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return Optional.empty();
		}
		return store.findByNurseCallId(tabletRuntimeState.nurseCallId());
	}

	private ActiveMissionContext toActiveMissionContext(MissionRuntimeState runtimeState, Mission mission) {
		return new ActiveMissionContext(
			true,
			runtimeState.missionId(),
			mission == null ? null : nameOf(mission.getTaskType()),
			nameOf(runtimeState.intent()),
			nameOf(runtimeState.missionStatus()),
			runtimeState.requestedTarget()
		);
	}

	private ActiveMissionContext toActiveMissionContext(Mission mission) {
		return new ActiveMissionContext(
			true,
			mission.getMissionId(),
			nameOf(mission.getTaskType()),
			nameOf(mission.getIntent()),
			nameOf(mission.getMissionStatus()),
			null
		);
	}

	private ActiveNurseCallContext toActiveNurseCallContext(NurseCallRuntimeState runtimeState) {
		return new ActiveNurseCallContext(
			true,
			runtimeState.nurseCallId(),
			nameOf(runtimeState.nurseCallStatus()),
			nameOf(runtimeState.priority())
		);
	}

	private ActiveNurseCallContext toActiveNurseCallContext(NurseCall nurseCall) {
		return new ActiveNurseCallContext(
			true,
			nurseCall.getNurseCallId(),
			nameOf(nurseCall.getNurseCallStatus()),
			nameOf(nurseCall.getPriority())
		);
	}

	private int resolveContextWindowSize(Integer contextWindowSize) {
		if (contextWindowSize == null) {
			return DEFAULT_CONTEXT_WINDOW_SIZE;
		}
		return contextWindowSize;
	}

	private boolean isIncluded(Boolean value) {
		return value == null || value;
	}

	private String nameOf(Enum<?> value) {
		if (value == null) {
			return null;
		}
		return value.name();
	}
}
