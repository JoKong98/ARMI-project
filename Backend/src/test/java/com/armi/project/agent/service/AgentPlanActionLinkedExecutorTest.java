package com.armi.project.agent.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.ObjectProvider;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionCategory;
import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanLoopMeta;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentState;
import com.armi.project.agent.dto.response.AgentPlanResponse.ExecutionMode;
import com.armi.project.agent.dto.response.AgentPlanResponse.NurseCallPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.dto.response.AgentPlanResponse.RetryPolicy;
import com.armi.project.agent.dto.response.AgentPlanResponse.RobotTaskPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.StaffPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.SystemControlPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.Urgency;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.common.runtime.store.NurseCallRuntimeStateStore;
import com.armi.project.controlpc.dto.EmergencyStopDispatchCommand;
import com.armi.project.controlpc.dto.RobotControlDispatchResult;
import com.armi.project.controlpc.dto.RobotTaskDispatchCommand;
import com.armi.project.controlpc.service.RobotControlDispatchService;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;
import com.armi.project.domain.patientinquiry.service.PatientInquiryService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.realtime.publisher.RealtimePublisher;

class AgentPlanActionLinkedExecutorTest {

	@Test
	@DisplayName("Router routes robot control, nurse call, and staff message executors")
	@SuppressWarnings("unchecked")
	void router_routesLinkedActionExecutors() {
		NurseCallService nurseCallService = mock(NurseCallService.class);
		MissionService missionService = mock(MissionService.class);
		PatientInquiryService patientInquiryService = mock(PatientInquiryService.class);
		SessionService sessionService = mock(SessionService.class);
		RealtimePublisher realtimePublisher = mock(RealtimePublisher.class);
		RobotControlDispatchService robotControlDispatchService = createFailingRobotControlDispatchService();
		ObjectProvider<NurseCallRuntimeStateStore> nurseCallRuntimeStateStoreProvider = mock(ObjectProvider.class);

		Mission mission = createMission(5008L);
		when(nurseCallService.hasActiveEmergencyNurseCall(101L)).thenReturn(false);
		when(nurseCallService.createNurseCall(5008L, 101L, NurseCallPriority.NORMAL))
			.thenReturn(createNurseCall());
		when(patientInquiryService.createPatientInquiry(
			5008L,
			101L,
			"I have a question.",
			"I have a question.",
			InquiryCategory.PATIENT_QUESTION
		)).thenReturn(createPatientInquiry());
		when(sessionService.getSession(3001L)).thenReturn(createSession());
		lenient().when(missionService.getMission(5008L)).thenReturn(mission);
		lenient().when(missionService.changeStatus(mission, MissionStatus.COMPLETED)).thenReturn(mission);

		BedStationService bedStationService = mock(BedStationService.class);
		when(bedStationService.getHomeContextByTabletId("TAB-05")).thenReturn(new BedStationHomeContext(10L, "R101", "1", 101L, "ROBOT-01"));

		AgentPlanActionRouter router = new AgentPlanActionRouter(List.of(
			new RobotControlActionExecutor(robotControlDispatchService),
			new StaffMessageActionExecutor(patientInquiryService, missionService, sessionService, bedStationService, realtimePublisher),
			new NurseCallActionExecutor(nurseCallService, missionService, sessionService, bedStationService, realtimePublisher, nurseCallRuntimeStateStoreProvider)
		));

		assertThat(router.route(
			createData(createPayload()),
			createAction(ActionType.INVOKE_CONTROL_PC, ActionCategory.COMMAND, PayloadRef.robotTaskPayload),
			createContext()
		).errorCode()).isEqualTo("CONTROL_PC_EXECUTOR_NOT_CONNECTED");
		assertThat(router.route(
			createData(createPayload()),
			createAction(ActionType.SAVE_STAFF_MESSAGE, ActionCategory.SAVE, PayloadRef.staffPayload),
			createContext()
		).success()).isTrue();
		assertThat(router.route(
			createData(createPayload()),
			createAction(ActionType.TRIGGER_NURSE_CALL, ActionCategory.EVENT, PayloadRef.nurseCallPayload),
			createContext()
		).success()).isTrue();
	}

	@Test
	@DisplayName("Robot control executor accepts systemControlPayload")
	void robotControlExecutor_acceptsSystemControlPayload() {
		AgentPlanActionRouter router = new AgentPlanActionRouter(List.of(
			new RobotControlActionExecutor(createFailingRobotControlDispatchService())
		));

		AgentPlanActionExecutionResult result = router.route(
			createData(createPayload()),
			createAction(ActionType.INVOKE_CONTROL_PC, ActionCategory.COMMAND, PayloadRef.systemControlPayload),
			null
		);

		assertThat(result.success()).isFalse();
		assertThat(result.errorCode()).isEqualTo("CONTROL_PC_EXECUTOR_NOT_CONNECTED");
	}

	@Test
	@DisplayName("Robot control executor rejects DELIVER_OBJECT without targetObject")
	void robotControlExecutor_rejectsDeliverObjectWithoutTargetObject() {
		RobotControlActionExecutor executor = new RobotControlActionExecutor(createFailingRobotControlDispatchService());

		assertThatThrownBy(() -> executor.execute(
			createData(createPayload(createRobotTaskPayload(Intent.DELIVER_OBJECT, null, "PATIENT_REACHABLE_AREA"))),
			createAction(ActionType.INVOKE_CONTROL_PC, ActionCategory.COMMAND, PayloadRef.robotTaskPayload),
			createContext()
		)).isInstanceOf(AgentClientException.class)
			.hasMessageContaining("robotTaskPayload.targetObject");
	}

	@Test
	@DisplayName("Robot control executor rejects DELIVER_OBJECT without handoverTargetLocation")
	void robotControlExecutor_rejectsDeliverObjectWithoutHandoverTargetLocation() {
		RobotControlActionExecutor executor = new RobotControlActionExecutor(createFailingRobotControlDispatchService());

		assertThatThrownBy(() -> executor.execute(
			createData(createPayload(createRobotTaskPayload(Intent.DELIVER_OBJECT, "water", null))),
			createAction(ActionType.INVOKE_CONTROL_PC, ActionCategory.COMMAND, PayloadRef.robotTaskPayload),
			createContext()
		)).isInstanceOf(AgentClientException.class)
			.hasMessageContaining("robotTaskPayload.handoverTargetLocation");
	}

	@Test
	@DisplayName("Robot control executor dispatches RETURN_HOME without target fields")
	void robotControlExecutor_dispatchesReturnHomeWithoutTarget() {
		RobotControlDispatchService robotControlDispatchService = mock(RobotControlDispatchService.class);
		when(robotControlDispatchService.dispatchRobotTask(any(RobotTaskDispatchCommand.class)))
			.thenReturn(new RobotControlDispatchResult(true, 5008L, "RECEIVED", null, "accepted"));
		RobotControlActionExecutor executor = new RobotControlActionExecutor(robotControlDispatchService);

		AgentPlanActionExecutionResult result = executor.execute(
			createData(createPayload(createRobotTaskPayload(Intent.RETURN_HOME, null, null))),
			createAction(ActionType.INVOKE_CONTROL_PC, ActionCategory.COMMAND, PayloadRef.robotTaskPayload),
			createContext()
		);

		ArgumentCaptor<RobotTaskDispatchCommand> commandCaptor =
			ArgumentCaptor.forClass(RobotTaskDispatchCommand.class);
		assertThat(result.success()).isTrue();
		verify(robotControlDispatchService).dispatchRobotTask(commandCaptor.capture());
		assertThat(commandCaptor.getValue().intent()).isEqualTo(Intent.RETURN_HOME);
		assertThat(commandCaptor.getValue().targetObject()).isNull();
		assertThat(commandCaptor.getValue().deliveryZone()).isNull();
		assertThat(commandCaptor.getValue().timeoutMs()).isEqualTo(3000);
		assertThat(commandCaptor.getValue().maxRetry()).isEqualTo(1);
	}

	@Test
	@DisplayName("Robot control executor dispatches EMERGENCY_STOP with systemControlPayload metadata")
	void robotControlExecutor_dispatchesEmergencyStop() {
		RobotControlDispatchService robotControlDispatchService = mock(RobotControlDispatchService.class);
		when(robotControlDispatchService.emergencyStop(any(EmergencyStopDispatchCommand.class)))
			.thenReturn(new RobotControlDispatchResult(true, 5008L, "SAFETY_STOP", null, "accepted"));
		RobotControlActionExecutor executor = new RobotControlActionExecutor(robotControlDispatchService);

		AgentPlanActionExecutionResult result = executor.execute(
			createData(createPayload()),
			createAction(ActionType.INVOKE_CONTROL_PC, ActionCategory.COMMAND, PayloadRef.systemControlPayload),
			null
		);

		ArgumentCaptor<EmergencyStopDispatchCommand> commandCaptor =
			ArgumentCaptor.forClass(EmergencyStopDispatchCommand.class);
		assertThat(result.success()).isTrue();
		verify(robotControlDispatchService).emergencyStop(commandCaptor.capture());
		assertThat(commandCaptor.getValue().robotId()).isEqualTo("ROBOT-01");
		assertThat(commandCaptor.getValue().tabletId()).isEqualTo("TAB-05");
		assertThat(commandCaptor.getValue().sessionId()).isEqualTo(3001L);
		assertThat(commandCaptor.getValue().patientId()).isEqualTo(101L);
		assertThat(commandCaptor.getValue().timeoutMs()).isEqualTo(3000);
		assertThat(commandCaptor.getValue().maxRetry()).isEqualTo(1);
	}

	@Test
	@DisplayName("Robot control executor rejects non-emergency systemControlPayload")
	void robotControlExecutor_rejectsNonEmergencySystemControlPayload() {
		RobotControlActionExecutor executor = new RobotControlActionExecutor(createFailingRobotControlDispatchService());

		assertThatThrownBy(() -> executor.execute(
			createData(createPayload(new SystemControlPayload(
				TaskType.SYSTEM_CONTROL,
				Intent.RETURN_HOME,
				"RETURN_HOME",
				"invalid",
				Urgency.NORMAL,
				"return",
				101L,
				3001L,
				7001L,
				Map.of("deviceId", "ROBOT-01")
			))),
			createAction(ActionType.INVOKE_CONTROL_PC, ActionCategory.COMMAND, PayloadRef.systemControlPayload),
			null
		)).isInstanceOf(AgentClientException.class)
			.hasMessageContaining("EMERGENCY_STOP");
	}

	private AgentPlanData createData(AgentPlanPayload payload) {
		return new AgentPlanData(
			7001L,
			"request-7001",
			3001L,
			101L,
			AgentState.SUCCESS,
			TaskType.ROBOT_ACTION,
			Intent.DELIVER_OBJECT,
			0.94,
			Urgency.NORMAL,
			"test problem",
			false,
			false,
			null,
			"test response",
			List.of(),
			payload,
			new AgentPlanLoopMeta(1, List.of(), "done", 10L),
			null
		);
	}

	private AgentPlanPayload createPayload() {
		return new AgentPlanPayload(
			createRobotTaskPayload(Intent.DELIVER_OBJECT, "water", "PATIENT_REACHABLE_AREA"),
			null,
			new StaffPayload(
				TaskType.STAFF_MESSAGE,
				Intent.SAVE_STAFF_MESSAGE,
				"PATIENT_QUESTION",
				"PATIENT_QUESTION",
				"I have a question.",
				"I have a question.",
				null,
				Urgency.NORMAL,
				"I have a question.",
				"NURSE",
				101L,
				3001L,
				7001L,
				Map.of()
			),
			new NurseCallPayload(
				TaskType.NURSE_CALL,
				Intent.CALL_NURSE,
				"NURSE_CALL",
				"help",
				Urgency.NORMAL,
				"please call a nurse",
				101L,
				3001L,
				7001L,
				Map.of()
			),
			new SystemControlPayload(
				TaskType.SYSTEM_CONTROL,
				Intent.EMERGENCY_STOP,
				"EMERGENCY_STOP",
				"emergency stop",
				Urgency.EMERGENCY,
				"stop",
				101L,
				3001L,
				7001L,
				Map.of("deviceId", "ROBOT-01", "tabletId", "TAB-05")
			)
		);
	}

	private AgentPlanPayload createPayload(RobotTaskPayload robotTaskPayload) {
		AgentPlanPayload payload = createPayload();
		return new AgentPlanPayload(
			robotTaskPayload,
			null,
			payload.staffPayload(),
			payload.nurseCallPayload(),
			payload.systemControlPayload()
		);
	}

	private AgentPlanPayload createPayload(SystemControlPayload systemControlPayload) {
		AgentPlanPayload payload = createPayload();
		return new AgentPlanPayload(
			payload.robotTaskPayload(),
			null,
			payload.staffPayload(),
			payload.nurseCallPayload(),
			systemControlPayload
		);
	}

	private RobotTaskPayload createRobotTaskPayload(Intent intent, String targetObject, String handoverTargetLocation) {
		return new RobotTaskPayload(
			TaskType.ROBOT_ACTION,
			intent,
			targetObject,
			null,
			handoverTargetLocation,
			Urgency.NORMAL,
			101L,
			3001L,
			7001L,
			Map.of("deviceId", "ROBOT-01")
		);
	}

	private RobotControlDispatchService createFailingRobotControlDispatchService() {
		RobotControlDispatchService robotControlDispatchService = mock(RobotControlDispatchService.class);
		lenient().when(robotControlDispatchService.dispatchRobotTask(any(RobotTaskDispatchCommand.class)))
			.thenReturn(RobotControlDispatchResult.failure(
				5008L,
				"CONTROL_PC_EXECUTOR_NOT_CONNECTED",
				"Control PC executor is not connected."
			));
		lenient().when(robotControlDispatchService.emergencyStop(any(EmergencyStopDispatchCommand.class)))
			.thenReturn(RobotControlDispatchResult.failure(
				5008L,
				"CONTROL_PC_EXECUTOR_NOT_CONNECTED",
				"Control PC executor is not connected."
			));
		return robotControlDispatchService;
	}

	private AgentPlanAction createAction(ActionType actionType, ActionCategory actionCategory, PayloadRef payloadRef) {
		return new AgentPlanAction(
			"ACT-001",
			actionType,
			actionCategory,
			ExecutionMode.SYNC,
			payloadRef,
			true,
			3000,
			new RetryPolicy(true, 1),
			"7001:" + actionType.name(),
			true
		);
	}

	private AgentPlanActionExecutionContext createContext() {
		Request request = Request.create(3001L, 101L);
		setField(request, "requestId", 7001L);
		request.changeStatus(RequestStatus.AI_PROCESSING);
		AgentPlanActionExecutionContext context = new AgentPlanActionExecutionContext(request, InputType.VOICE);
		context.addResult(AgentPlanActionExecutionResult.success(
			"ACT-SAVE-001",
			ActionType.SAVE_REQUEST_MISSION,
			"5008",
			"SAVE_REQUEST_MISSION action executed."
		));
		return context;
	}

	private NurseCall createNurseCall() {
		NurseCall nurseCall = NurseCall.create(5008L, 101L, NurseCallPriority.NORMAL);
		setField(nurseCall, "nurseCallId", 9001L);
		return nurseCall;
	}

	private PatientInquiry createPatientInquiry() {
		PatientInquiry patientInquiry = PatientInquiry.create(
			5008L,
			101L,
			"I have a question.",
			"I have a question.",
			InquiryCategory.PATIENT_QUESTION
		);
		setField(patientInquiry, "patientInquiryId", 3001L);
		return patientInquiry;
	}

	private Session createSession() {
		Session session = Session.create(101L, "TAB-05", 12L);
		setField(session, "sessionId", 3001L);
		return session;
	}

	private Mission createMission(Long missionId) {
		Mission mission = Mission.create(7001L, 3001L, TaskType.NURSE_CALL, Intent.CALL_NURSE, InputType.VOICE);
		setField(mission, "missionId", missionId);
		return mission;
	}
}
