package com.armi.project.domain.request.entity;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.RequestErrorCode;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class RequestTest {

	private Request createRequest() {
		return Request.create(1L, 1L);
	}

	@Test
	@DisplayName("정상 전이: RECEIVED → AI_PROCESSING")
	void changeStatus_validTransition() {
		Request request = createRequest();

		request.changeStatus(RequestStatus.AI_PROCESSING);

		assertThat(request.getRequestStatus()).isEqualTo(RequestStatus.AI_PROCESSING);
	}

	@Test
	@DisplayName("정상 전이: RECEIVED → AI_PROCESSING → FAILED")
	void changeStatus_aiProcessingToFailed_success() {
		Request request = createRequest();

		request.changeStatus(RequestStatus.AI_PROCESSING);
		request.changeStatus(RequestStatus.FAILED);

		assertThat(request.getRequestStatus()).isEqualTo(RequestStatus.FAILED);
	}

	@Test
	@DisplayName("허용되지 않은 전이 시 BusinessException이 발생한다")
	void changeStatus_invalidTransition_throwsBusinessException() {
		Request request = createRequest();

		assertThatThrownBy(() -> request.changeStatus(RequestStatus.COMPLETED))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(RequestErrorCode.INVALID_STATUS_TRANSITION));
	}

	@Test
	@DisplayName("역행 전이 시 BusinessException이 발생한다")
	void changeStatus_reverseTransition_throwsBusinessException() {
		Request request = createRequest();
		request.changeStatus(RequestStatus.AI_PROCESSING);

		assertThatThrownBy(() -> request.changeStatus(RequestStatus.RECEIVED))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(RequestErrorCode.INVALID_STATUS_TRANSITION));
	}

	@Test
	@DisplayName("종료 상태에서 추가 전이 시 BusinessException이 발생한다")
	void changeStatus_fromTerminal_throwsBusinessException() {
		Request request = createRequest();
		request.changeStatus(RequestStatus.FAILED);

		assertThatThrownBy(() -> request.changeStatus(RequestStatus.AI_PROCESSING))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(RequestErrorCode.INVALID_STATUS_TRANSITION));
	}

	@Test
	@DisplayName("동일 상태로 전이 시 BusinessException이 발생한다")
	void changeStatus_sameState_throwsBusinessException() {
		Request request = createRequest();

		assertThatThrownBy(() -> request.changeStatus(RequestStatus.RECEIVED))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(RequestErrorCode.INVALID_STATUS_TRANSITION));
	}

	@Test
	@DisplayName("Request 최초 생성 시 상태는 RECEIVED이다")
	void create_initialStatus_isReceived() {
		Request request = createRequest();

		assertThat(request.getRequestStatus()).isEqualTo(RequestStatus.RECEIVED);
	}
}
