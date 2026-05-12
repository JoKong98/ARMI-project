package com.armi.project.agent.converter;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import org.springframework.stereotype.Component;

import com.armi.project.agent.dto.response.AgentContextToolResponse.ActiveMissionContext;
import com.armi.project.agent.dto.response.AgentContextToolResponse.ActiveNurseCallContext;
import com.armi.project.agent.dto.response.AgentContextToolResponse.ConversationMessage;
import com.armi.project.agent.dto.response.AgentContextToolResponse.TabletRuntimeContext;
import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.NurseCallRuntimeState;
import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.nursecall.entity.NurseCall;

@Component
public class AgentContextToolConverter {

	public List<ConversationMessage> toConversationHistory(List<ChatMessage> messages) {
		List<ChatMessage> ordered = new ArrayList<>(messages);
		Collections.reverse(ordered);

		List<ConversationMessage> history = new ArrayList<>();
		for (ChatMessage message : ordered) {
			history.add(new ConversationMessage("USER", message.getUserText(), message.getCreatedAt()));
			if (message.getAiResponseText() != null && message.getRespondedAt() != null) {
				history.add(new ConversationMessage("AI", message.getAiResponseText(), message.getRespondedAt()));
			}
		}
		return history;
	}

	public TabletRuntimeContext toTabletRuntimeContext(TabletRuntimeState state) {
		return new TabletRuntimeContext(
			state.hasActiveSession(),
			state.hasActiveMission(),
			state.hasActiveNurseCall(),
			state.robotId(),
			state.bedStationId(),
			state.updatedAt()
		);
	}

	public ActiveMissionContext toActiveMissionContext(MissionRuntimeState runtimeState, Mission mission) {
		return new ActiveMissionContext(
			true,
			runtimeState.missionId(),
			mission == null ? null : nameOf(mission.getTaskType()),
			nameOf(runtimeState.intent()),
			nameOf(runtimeState.missionStatus()),
			runtimeState.requestedTarget()
		);
	}

	public ActiveMissionContext toActiveMissionContext(Mission mission) {
		return new ActiveMissionContext(
			true,
			mission.getMissionId(),
			nameOf(mission.getTaskType()),
			nameOf(mission.getIntent()),
			nameOf(mission.getMissionStatus()),
			null
		);
	}

	public ActiveNurseCallContext toActiveNurseCallContext(NurseCallRuntimeState runtimeState) {
		return new ActiveNurseCallContext(
			true,
			runtimeState.nurseCallId(),
			nameOf(runtimeState.nurseCallStatus()),
			nameOf(runtimeState.priority())
		);
	}

	public ActiveNurseCallContext toActiveNurseCallContext(NurseCall nurseCall) {
		return new ActiveNurseCallContext(
			true,
			nurseCall.getNurseCallId(),
			nameOf(nurseCall.getNurseCallStatus()),
			nameOf(nurseCall.getPriority())
		);
	}

	private String nameOf(Enum<?> value) {
		if (value == null) {
			return null;
		}
		return value.name();
	}
}
