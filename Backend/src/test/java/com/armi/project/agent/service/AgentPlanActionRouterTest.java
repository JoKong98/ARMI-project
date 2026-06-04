package com.armi.project.agent.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;

import java.util.List;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionCategory;
import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.ExecutionMode;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.dto.response.AgentPlanResponse.RetryPolicy;
import com.armi.project.agent.exception.AgentClientException;

class AgentPlanActionRouterTest {

	@Test
	@DisplayName("ActionType에 매핑된 Executor로 실행을 위임한다")
	void route_delegatesToMappedExecutor() {
		AgentPlanActionExecutor executor = Mockito.spy(new TestActionExecutor(
			ActionType.SAVE_REQUEST_MISSION,
			PayloadRef.requestRecordPayload
		));
		AgentPlanActionRouter router = new AgentPlanActionRouter(List.of(executor));
		AgentPlanAction action = createAction(ActionType.SAVE_REQUEST_MISSION, PayloadRef.requestRecordPayload);

		AgentPlanActionExecutionResult result = router.route(null, action, null);

		assertThat(result.success()).isTrue();
		assertThat(result.actionType()).isEqualTo(ActionType.SAVE_REQUEST_MISSION);
		verify(executor).execute(null, action, null);
	}

	@Test
	@DisplayName("매핑된 Executor가 없는 ActionType이면 예외가 발생한다")
	void route_unsupportedActionType_throwsException() {
		AgentPlanActionExecutor executor = new TestActionExecutor(
			ActionType.SAVE_REQUEST_MISSION,
			PayloadRef.requestRecordPayload
		);
		AgentPlanActionRouter router = new AgentPlanActionRouter(List.of(executor));
		AgentPlanAction action = createAction(ActionType.INVOKE_CONTROL_PC, PayloadRef.robotTaskPayload);

		assertThatThrownBy(() -> router.route(null, action, null))
			.isInstanceOf(AgentClientException.class)
			.hasMessageContaining("지원하지 않는 Agent ActionType입니다");
	}

	@Test
	@DisplayName("같은 ActionType을 지원하는 Executor가 중복 등록되면 예외가 발생한다")
	void constructor_duplicateActionType_throwsException() {
		AgentPlanActionExecutor first = new TestActionExecutor(
			ActionType.SAVE_REQUEST_MISSION,
			PayloadRef.requestRecordPayload
		);
		AgentPlanActionExecutor second = new TestActionExecutor(
			ActionType.SAVE_REQUEST_MISSION,
			PayloadRef.requestRecordPayload
		);

		assertThatThrownBy(() -> new AgentPlanActionRouter(List.of(first, second)))
			.isInstanceOf(IllegalStateException.class)
			.hasMessageContaining("중복된 Agent Action Executor 매핑입니다");
	}

	private AgentPlanAction createAction(ActionType actionType, PayloadRef payloadRef) {
		return new AgentPlanAction(
			"ACT-001",
			actionType,
			ActionCategory.SAVE,
			ExecutionMode.SYNC,
			payloadRef,
			true,
			3000,
			new RetryPolicy(true, 1),
			"7001:" + actionType.name(),
			true
		);
	}

	private static class TestActionExecutor implements AgentPlanActionExecutor {

		private final ActionType actionType;
		private final PayloadRef payloadRef;

		private TestActionExecutor(ActionType actionType, PayloadRef payloadRef) {
			this.actionType = actionType;
			this.payloadRef = payloadRef;
		}

		@Override
		public ActionType actionType() {
			return actionType;
		}

		@Override
		public PayloadRef payloadRef() {
			return payloadRef;
		}

		@Override
		public AgentPlanActionExecutionResult execute(
			AgentPlanData data,
			AgentPlanAction action,
			AgentPlanActionExecutionContext context
		) {
			return AgentPlanActionExecutionResult.success(
				action.actionId(),
				action.actionType(),
				null,
				"실행 완료"
			);
		}
	}
}
