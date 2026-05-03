package com.armi.project.agent.service;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;

class AgentPlanActionExecutorTest {

	private final AgentPlanActionExecutor executor = new TestActionExecutor();

	@Test
	@DisplayName("Executor는 자신이 담당하는 ActionType 지원 여부를 판단한다")
	void supports_returnsTrueOnlyForOwnedActionType() {
		assertThat(executor.supports(ActionType.SAVE_REQUEST_MISSION)).isTrue();
		assertThat(executor.supports(ActionType.INVOKE_CONTROL_PC)).isFalse();
	}

	@Test
	@DisplayName("Action 실행 성공 결과는 success=true와 결과 참조 ID를 반환한다")
	void successResult_containsExecutionSuccessCriteria() {
		AgentPlanActionExecutionResult result = AgentPlanActionExecutionResult.success(
			"ACT-001",
			ActionType.SAVE_REQUEST_MISSION,
			"mission-1",
			"저장 완료"
		);

		assertThat(result.success()).isTrue();
		assertThat(result.actionId()).isEqualTo("ACT-001");
		assertThat(result.actionType()).isEqualTo(ActionType.SAVE_REQUEST_MISSION);
		assertThat(result.resultRefId()).isEqualTo("mission-1");
		assertThat(result.errorCode()).isNull();
	}

	@Test
	@DisplayName("Action 실행 실패 결과는 success=false와 실패 사유를 반환한다")
	void failureResult_containsExecutionFailureCriteria() {
		AgentPlanActionExecutionResult result = AgentPlanActionExecutionResult.failure(
			"ACT-001",
			ActionType.SAVE_REQUEST_MISSION,
			"INVALID_PAYLOAD",
			"payloadRef가 올바르지 않습니다."
		);

		assertThat(result.success()).isFalse();
		assertThat(result.actionId()).isEqualTo("ACT-001");
		assertThat(result.actionType()).isEqualTo(ActionType.SAVE_REQUEST_MISSION);
		assertThat(result.resultRefId()).isNull();
		assertThat(result.errorCode()).isEqualTo("INVALID_PAYLOAD");
	}

	private static class TestActionExecutor implements AgentPlanActionExecutor {

		@Override
		public ActionType actionType() {
			return ActionType.SAVE_REQUEST_MISSION;
		}

		@Override
		public PayloadRef payloadRef() {
			return PayloadRef.requestRecordPayload;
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
