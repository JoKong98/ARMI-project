package com.armi.project.domain.request.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.CommonErrorCode;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.request.converter.RequestStatusConverter;
import com.armi.project.domain.request.dto.response.RequestStatusResponse;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.request.service.RequestService;

@ExtendWith(MockitoExtension.class)
class RequestStatusFacadeTest {

	@Mock
	private RequestService requestService;

	@Mock
	private MissionRepository missionRepository;

	@Mock
	private ChatMessageRepository chatMessageRepository;

	private RequestStatusConverter requestStatusConverter;

	private RequestStatusFacade requestStatusFacade;

	@BeforeEach
	void setUp() {
		requestStatusConverter = new RequestStatusConverter();
		requestStatusFacade = new RequestStatusFacade(
			requestService,
			missionRepository,
			chatMessageRepository,
			requestStatusConverter
		);
	}

	@Test
	@DisplayName("request, mission summary, latest message를 조립해 반환한다")
	void getRequestStatus_returnsRequestMissionAndLatestMessage() {
		Request request = createRequest(RequestStatus.COMPLETED);
		Mission mission = createMission(MissionStatus.IN_PROGRESS, null);
		ChatMessage message = createChatMessage("물 가져다줘", "물을 가져다드릴게요.");

		when(requestService.getRequest(7001L)).thenReturn(request);
		when(missionRepository.findTopByRequestIdOrderByUpdatedAtDesc(7001L)).thenReturn(Optional.of(mission));
		when(chatMessageRepository.findTopByRequestIdOrderByCreatedAtDesc(7001L)).thenReturn(Optional.of(message));

		RequestStatusResponse response = requestStatusFacade.getRequestStatus(7001L);

		assertThat(response.requestId()).isEqualTo(7001L);
		assertThat(response.sessionId()).isEqualTo(3001L);
		assertThat(response.requestStatus()).isEqualTo("COMPLETED");
		assertThat(response.mission().missionId()).isEqualTo(5001L);
		assertThat(response.mission().missionStatus()).isEqualTo("IN_PROGRESS");
		assertThat(response.mission().taskType()).isEqualTo("ROBOT_ACTION");
		assertThat(response.mission().intent()).isEqualTo("DELIVER_OBJECT");
		assertThat(response.latestMessage().chatMessageId()).isEqualTo(11001L);
		assertThat(response.latestMessage().userText()).isEqualTo("물 가져다줘");
		assertThat(response.latestMessage().aiResponseText()).isEqualTo("물을 가져다드릴게요.");
		assertThat(response.failReason()).isNull();
	}

	@Test
	@DisplayName("request에 연결된 mission이 없으면 mission은 null이다")
	void getRequestStatus_withoutMission_returnsNullMission() {
		Request request = createRequest(RequestStatus.AI_PROCESSING);
		ChatMessage message = createChatMessage("물 가져다줘", null);

		when(requestService.getRequest(7001L)).thenReturn(request);
		when(missionRepository.findTopByRequestIdOrderByUpdatedAtDesc(7001L)).thenReturn(Optional.empty());
		when(chatMessageRepository.findTopByRequestIdOrderByCreatedAtDesc(7001L)).thenReturn(Optional.of(message));

		RequestStatusResponse response = requestStatusFacade.getRequestStatus(7001L);

		assertThat(response.mission()).isNull();
		assertThat(response.latestMessage()).isNotNull();
		assertThat(response.failReason()).isNull();
	}

	@Test
	@DisplayName("request에 연결된 latest message가 없으면 latestMessage는 null이다")
	void getRequestStatus_withoutLatestMessage_returnsNullLatestMessage() {
		Request request = createRequest(RequestStatus.COMPLETED);
		Mission mission = createMission(MissionStatus.FAILED, "robot unavailable");

		when(requestService.getRequest(7001L)).thenReturn(request);
		when(missionRepository.findTopByRequestIdOrderByUpdatedAtDesc(7001L)).thenReturn(Optional.of(mission));
		when(chatMessageRepository.findTopByRequestIdOrderByCreatedAtDesc(7001L)).thenReturn(Optional.empty());

		RequestStatusResponse response = requestStatusFacade.getRequestStatus(7001L);

		assertThat(response.latestMessage()).isNull();
		assertThat(response.failReason()).isEqualTo("robot unavailable");
	}

	@Test
	@DisplayName("requestId를 찾을 수 없으면 404 예외를 그대로 전파한다")
	void getRequestStatus_notFound_throws404() {
		when(requestService.getRequest(9999L)).thenThrow(new BusinessException(CommonErrorCode.RESOURCE_NOT_FOUND));

		assertThatThrownBy(() -> requestStatusFacade.getRequestStatus(9999L))
			.isInstanceOf(BusinessException.class)
			.extracting("errorCode")
			.isEqualTo(CommonErrorCode.RESOURCE_NOT_FOUND);
	}

	private Request createRequest(RequestStatus status) {
		Request request = Request.create(3001L, 101L);
		setField(request, "requestId", 7001L);
		if (status != RequestStatus.RECEIVED) {
			setField(request, "requestStatus", status);
		}
		return request;
	}

	private Mission createMission(MissionStatus status, String failReason) {
		Mission mission = Mission.create(7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		setField(mission, "missionId", 5001L);
		setField(mission, "missionStatus", status);
		setField(mission, "failReason", failReason);
		return mission;
	}

	private ChatMessage createChatMessage(String userText, String aiResponseText) {
		ChatMessage message = ChatMessage.create(7001L, 3001L, 101L, userText);
		setField(message, "chatMessageId", 11001L);
		if (aiResponseText != null) {
			message.respond(aiResponseText, Intent.DELIVER_OBJECT, TaskType.ROBOT_ACTION);
		}
		return message;
	}
}
