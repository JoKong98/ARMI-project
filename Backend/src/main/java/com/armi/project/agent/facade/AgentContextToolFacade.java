package com.armi.project.agent.facade;

import java.util.List;
import java.util.Optional;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

import com.armi.project.agent.converter.AgentContextToolConverter;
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
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.patient.service.PatientService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Slf4j
@Component
@RequiredArgsConstructor
public class AgentContextToolFacade {

	private static final int DEFAULT_CONTEXT_WINDOW_SIZE = 5;
	private static final int MAX_CONTEXT_WINDOW_SIZE = 10;

	private final SessionService sessionService;
	private final PatientService patientService;
	private final ChatMessageService chatMessageService;
	private final MissionService missionService;
	private final NurseCallService nurseCallService;
	private final AgentContextToolConverter converter;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;
	private final ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;
	private final ObjectProvider<NurseCallRuntimeStateStore> nurseCallRuntimeStateStoreProvider;

	public AgentContextToolResponse getContext(AgentContextToolRequest request) {
		validateContextToolRequest(request);
		Session session = sessionService.getSession(request.sessionId());
		validateContextAccess(request, session);
		patientService.validatePatientExists(request.patientId());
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
		List<ChatMessage> messages = chatMessageService.findContextMessages(
			request.sessionId(),
			request.requestId(),
			resolveContextWindowSize(request.contextWindowSize())
		);
		return converter.toConversationHistory(messages);
	}

	private TabletRuntimeContext getTabletRuntimeContext(
		AgentContextToolRequest request,
		TabletRuntimeState tabletRuntimeState
	) {
		if (!isIncluded(request.includeTabletRuntime()) || tabletRuntimeState == null) {
			return TabletRuntimeContext.empty();
		}
		return converter.toTabletRuntimeContext(tabletRuntimeState);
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
			Mission mission = missionService.findMission(runtimeState.get().missionId()).orElse(null);
			return converter.toActiveMissionContext(runtimeState.get(), mission);
		}
		return missionService.findLatestActiveMission(request.sessionId())
			.map(converter::toActiveMissionContext)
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
			return converter.toActiveNurseCallContext(runtimeState.get());
		}
		return nurseCallService.findLatestActiveNurseCall(request.patientId())
			.map(converter::toActiveNurseCallContext)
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

	private int resolveContextWindowSize(Integer contextWindowSize) {
		if (contextWindowSize == null) {
			return DEFAULT_CONTEXT_WINDOW_SIZE;
		}
		return contextWindowSize;
	}

	private boolean isIncluded(Boolean value) {
		return value == null || value;
	}
}
