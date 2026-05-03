package com.armi.project.agent.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.data.domain.Pageable;

import com.armi.project.agent.dto.request.AgentContextToolRequest;
import com.armi.project.agent.dto.response.AgentContextToolResponse;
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
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;
import com.armi.project.domain.patient.repository.PatientRepository;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.repository.SessionRepository;

@ExtendWith(MockitoExtension.class)
class AgentContextToolServiceImplTest {

	@Mock
	private SessionRepository sessionRepository;

	@Mock
	private PatientRepository patientRepository;

	@Mock
	private ChatMessageRepository chatMessageRepository;

	@Mock
	private MissionRepository missionRepository;

	@Mock
	private NurseCallRepository nurseCallRepository;

	@Mock
	private ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	@Mock
	private ObjectProvider<NurseCallRuntimeStateStore> nurseCallRuntimeStateStoreProvider;

	@Mock
	private TabletRuntimeStateStore tabletRuntimeStateStore;

	@Mock
	private MissionRuntimeStateStore missionRuntimeStateStore;

	@Mock
	private NurseCallRuntimeStateStore nurseCallRuntimeStateStore;

	@Test
	@DisplayName("요청 옵션에 맞춰 Agent 문맥 정보를 조회한다")
	void getContext_success() {
		AgentContextToolServiceImpl service = createService();
		AgentContextToolRequest request = createRequest();
		ChatMessage chatMessage = createChatMessage();
		TabletRuntimeState tabletRuntimeState = createTabletRuntimeState();
		MissionRuntimeState missionRuntimeState = createMissionRuntimeState();
		NurseCallRuntimeState nurseCallRuntimeState = createNurseCallRuntimeState();

		when(sessionRepository.findById(3001L)).thenReturn(Optional.of(createSession("TAB-05", 101L)));
		when(patientRepository.existsById(101L)).thenReturn(true);
		when(chatMessageRepository.findCompletedContextMessages(any(), any(), any(Pageable.class)))
			.thenReturn(List.of(chatMessage));
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(tabletRuntimeStateStore);
		when(tabletRuntimeStateStore.findByTabletId("TAB-05")).thenReturn(Optional.of(tabletRuntimeState));
		when(missionRuntimeStateStoreProvider.getIfAvailable()).thenReturn(missionRuntimeStateStore);
		when(missionRuntimeStateStore.findByMissionId(4998L)).thenReturn(Optional.of(missionRuntimeState));
		when(missionRepository.findById(4998L)).thenReturn(Optional.of(createMission()));
		when(nurseCallRuntimeStateStoreProvider.getIfAvailable()).thenReturn(nurseCallRuntimeStateStore);
		when(nurseCallRuntimeStateStore.findByNurseCallId(9001L)).thenReturn(Optional.of(nurseCallRuntimeState));

		AgentContextToolResponse response = service.getContext(request);

		assertThat(response.success()).isTrue();
		assertThat(response.data().requestId()).isEqualTo(7001L);
		assertThat(response.data().conversationHistory()).hasSize(2);
		assertThat(response.data().conversationHistory().get(0).speaker()).isEqualTo("USER");
		assertThat(response.data().conversationHistory().get(1).speaker()).isEqualTo("AI");
		assertThat(response.data().activeMission().hasActiveMission()).isTrue();
		assertThat(response.data().activeMission().taskType()).isEqualTo("ROBOT_ACTION");
		assertThat(response.data().activeMission().requestedTarget()).isEqualTo("주스");
		assertThat(response.data().activeNurseCall().hasActiveNurseCall()).isTrue();
		assertThat(response.data().tabletRuntime().hasActiveSession()).isTrue();
	}

	@Test
	@DisplayName("include 옵션이 false이면 해당 문맥을 기본값으로 반환한다")
	void getContext_includeOptionsFalse() {
		AgentContextToolServiceImpl service = createService();
		AgentContextToolRequest request = new AgentContextToolRequest(
			7001L,
			3001L,
			"TAB-05",
			101L,
			5,
			false,
			false,
			false,
			false
		);

		when(sessionRepository.findById(3001L)).thenReturn(Optional.of(createSession("TAB-05", 101L)));
		when(patientRepository.existsById(101L)).thenReturn(true);
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(null);

		AgentContextToolResponse response = service.getContext(request);

		assertThat(response.data().conversationHistory()).isEmpty();
		assertThat(response.data().activeMission().hasActiveMission()).isFalse();
		assertThat(response.data().activeNurseCall().hasActiveNurseCall()).isFalse();
		assertThat(response.data().tabletRuntime().hasActiveSession()).isFalse();
	}

	@Test
	@DisplayName("세션과 요청 환자/태블릿이 다르면 접근 거부 예외가 발생한다")
	void getContext_accessDenied() {
		AgentContextToolServiceImpl service = createService();

		when(sessionRepository.findById(3001L)).thenReturn(Optional.of(createSession("TAB-99", 101L)));

		assertThatThrownBy(() -> service.getContext(createRequest()))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(AgentToolErrorCode.CONTEXT_ACCESS_DENIED));
	}

	@Test
	@DisplayName("contextWindowSize가 상한을 넘으면 요청 형식 예외가 발생한다")
	void getContext_invalidContextWindowSize() {
		AgentContextToolServiceImpl service = createService();
		AgentContextToolRequest request = new AgentContextToolRequest(
			7001L,
			3001L,
			"TAB-05",
			101L,
			11,
			true,
			true,
			true,
			true
		);

		assertThatThrownBy(() -> service.getContext(request))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(AgentToolErrorCode.INVALID_CONTEXT_REQUEST));
	}

	@Test
	@DisplayName("대화 이력 조회 시 현재 처리 중인 requestId를 제외한다")
	void getContext_excludesCurrentRequestFromConversationHistory() {
		AgentContextToolServiceImpl service = createService();

		when(sessionRepository.findById(3001L)).thenReturn(Optional.of(createSession("TAB-05", 101L)));
		when(patientRepository.existsById(101L)).thenReturn(true);
		when(chatMessageRepository.findCompletedContextMessages(any(), any(), any(Pageable.class)))
			.thenReturn(List.of());
		when(tabletRuntimeStateStoreProvider.getIfAvailable()).thenReturn(null);
		when(missionRepository.findTopBySessionIdAndMissionStatusInOrderByUpdatedAtDesc(any(), any()))
			.thenReturn(Optional.empty());
		when(nurseCallRepository.findTopByPatientIdAndNurseCallStatusInOrderByCreatedAtDesc(any(), any()))
			.thenReturn(Optional.empty());

		service.getContext(createRequest());

		verify(chatMessageRepository).findCompletedContextMessages(
			org.mockito.ArgumentMatchers.eq(3001L),
			org.mockito.ArgumentMatchers.eq(7001L),
			any(Pageable.class)
		);
	}

	private AgentContextToolServiceImpl createService() {
		return new AgentContextToolServiceImpl(
			sessionRepository,
			patientRepository,
			chatMessageRepository,
			missionRepository,
			nurseCallRepository,
			tabletRuntimeStateStoreProvider,
			missionRuntimeStateStoreProvider,
			nurseCallRuntimeStateStoreProvider
		);
	}

	private AgentContextToolRequest createRequest() {
		return new AgentContextToolRequest(
			7001L,
			3001L,
			"TAB-05",
			101L,
			5,
			true,
			true,
			true,
			true
		);
	}

	private Session createSession(String tabletId, Long patientId) {
		Session session = Session.create(patientId, tabletId, 12L);
		setField(session, "sessionId", 3001L);
		return session;
	}

	private ChatMessage createChatMessage() {
		ChatMessage chatMessage = ChatMessage.create(7000L, 3001L, 101L, "물 좀 가져다줘");
		chatMessage.respond("네, 물을 가져다드릴게요.", Intent.DELIVER_OBJECT, TaskType.ROBOT_ACTION);
		setField(chatMessage, "createdAt", OffsetDateTime.parse("2026-04-24T10:29:10+09:00"));
		setField(chatMessage, "respondedAt", OffsetDateTime.parse("2026-04-24T10:29:12+09:00"));
		return chatMessage;
	}

	private TabletRuntimeState createTabletRuntimeState() {
		return new TabletRuntimeState(
			"TAB-05",
			101L,
			12L,
			"ROBOT-01",
			3001L,
			4998L,
			9001L,
			true,
			true,
			true,
			OffsetDateTime.parse("2026-04-24T10:30:00+09:00")
		);
	}

	private MissionRuntimeState createMissionRuntimeState() {
		return new MissionRuntimeState(
			4998L,
			7000L,
			3001L,
			101L,
			"TAB-05",
			12L,
			"ROBOT-01",
			Intent.DELIVER_OBJECT,
			MissionStatus.IN_PROGRESS,
			"주스",
			null,
			null,
			null,
			List.of(),
			null,
			null,
			null,
			null,
			null,
			OffsetDateTime.parse("2026-04-24T10:30:00+09:00")
		);
	}

	private NurseCallRuntimeState createNurseCallRuntimeState() {
		return new NurseCallRuntimeState(
			9001L,
			4998L,
			101L,
			12L,
			NurseCallPriority.NORMAL,
			NurseCallStatus.PENDING,
			null,
			OffsetDateTime.parse("2026-04-24T10:28:00+09:00"),
			null,
			OffsetDateTime.parse("2026-04-24T10:30:00+09:00")
		);
	}

	private Mission createMission() {
		Mission mission = Mission.create(7000L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		setField(mission, "missionId", 4998L);
		return mission;
	}
}
