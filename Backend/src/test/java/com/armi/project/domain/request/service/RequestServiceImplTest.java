package com.armi.project.domain.request.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.Collection;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.CommonErrorCode;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.request.repository.RequestRepository;

@ExtendWith(MockitoExtension.class)
class RequestServiceImplTest {

	@Mock
	private RequestRepository requestRepository;

	@InjectMocks
	private RequestServiceImpl requestService;

	@Test
	@DisplayName("새 요청을 RECEIVED 상태로 생성한다")
	void createRequest_success() {
		Request request = createRequest(7001L);

		when(requestRepository.save(any(Request.class))).thenReturn(request);

		Request result = requestService.createRequest(3001L, 101L);

		assertThat(result.getRequestId()).isEqualTo(7001L);
		assertThat(result.getRequestStatus()).isEqualTo(RequestStatus.RECEIVED);
	}

	@Test
	@DisplayName("requestId로 요청을 조회한다")
	void getRequest_success() {
		Request request = createRequest(7001L);
		when(requestRepository.findById(7001L)).thenReturn(Optional.of(request));

		Request result = requestService.getRequest(7001L);

		assertThat(result).isSameAs(request);
	}

	@Test
	@DisplayName("requestId에 해당하는 요청이 없으면 404 예외를 던진다")
	void getRequest_notFound_throws404() {
		when(requestRepository.findById(9999L)).thenReturn(Optional.empty());

		assertThatThrownBy(() -> requestService.getRequest(9999L))
			.isInstanceOf(BusinessException.class)
			.extracting("errorCode")
			.isEqualTo(CommonErrorCode.RESOURCE_NOT_FOUND);
	}

	@Test
	@DisplayName("요청 상태를 AI_PROCESSING으로 변경하고 저장한다")
	void changeStatus_toAiProcessing_success() {
		Request request = createRequest(7001L);

		when(requestRepository.save(request)).thenReturn(request);

		Request result = requestService.changeStatus(request, RequestStatus.AI_PROCESSING);

		assertThat(result.getRequestStatus()).isEqualTo(RequestStatus.AI_PROCESSING);
	}

	@Test
	@DisplayName("AI_PROCESSING 요청을 FAILED 상태로 변경하고 저장한다")
	void failRequest_fromAiProcessing_success() {
		Request request = createRequest(7001L);
		request.changeStatus(RequestStatus.AI_PROCESSING);

		when(requestRepository.save(request)).thenReturn(request);

		Request result = requestService.failRequest(request);

		assertThat(result.getRequestStatus()).isEqualTo(RequestStatus.FAILED);
	}

	@Test
	@DisplayName("active conversation request uses sessionId and conversation statuses")
	void hasActiveConversationRequest_usesSessionIdAndConversationStatuses() {
		when(requestRepository.existsBySessionIdAndRequestStatusIn(any(), any())).thenReturn(true);

		boolean result = requestService.hasActiveConversationRequest(3001L);

		ArgumentCaptor<Collection<RequestStatus>> captor = ArgumentCaptor.forClass(Collection.class);
		assertThat(result).isTrue();
		verify(requestRepository).existsBySessionIdAndRequestStatusIn(eq(3001L), captor.capture());
		assertThat(captor.getValue()).containsExactlyInAnyOrder(
			RequestStatus.RECEIVED,
			RequestStatus.AI_PROCESSING
		);
	}

	@Test
	@DisplayName("deprecated hasActiveRequestByPatient still uses patientId")
	void hasActiveRequestByPatient_usesPatientId() {
		when(requestRepository.existsByPatientIdAndRequestStatusIn(any(), any())).thenReturn(true);

		boolean result = requestService.hasActiveRequestByPatient(101L);

		assertThat(result).isTrue();
		verify(requestRepository).existsByPatientIdAndRequestStatusIn(eq(101L), any());
	}

	private Request createRequest(Long requestId) {
		Request request = Request.create(3001L, 101L);
		setField(request, "requestId", requestId);
		return request;
	}
}
