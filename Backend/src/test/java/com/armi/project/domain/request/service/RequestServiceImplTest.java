package com.armi.project.domain.request.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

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

	private Request createRequest(Long requestId) {
		Request request = Request.create(3001L, 101L);
		setField(request, "requestId", requestId);
		return request;
	}
}
