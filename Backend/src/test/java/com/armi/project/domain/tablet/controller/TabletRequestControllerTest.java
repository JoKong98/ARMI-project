package com.armi.project.domain.tablet.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.authentication;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.time.OffsetDateTime;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.web.method.annotation.AuthenticationPrincipalArgumentResolver;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.GlobalExceptionHandler;
import com.armi.project.common.exception.RequestErrorCode;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.controlpc.service.RobotControlDispatchService;
import com.armi.project.domain.tablet.dto.request.QuickPutBackItemCode;
import com.armi.project.domain.tablet.dto.response.QuickPutBackResponse;
import com.armi.project.domain.tablet.dto.response.EmergencyStopResponse;
import com.armi.project.domain.tablet.dto.response.ReturnHomeResponse;
import com.armi.project.domain.tablet.facade.TabletRequestFacade;

class TabletRequestControllerTest {

	private TabletRequestFacade tabletRequestFacade;
	private MockMvc mockMvc;

	@BeforeEach
	void setUp() {
		tabletRequestFacade = mock(TabletRequestFacade.class);
		mockMvc = MockMvcBuilders
			.standaloneSetup(new TabletRequestController(tabletRequestFacade))
			.setControllerAdvice(new GlobalExceptionHandler())
			.setCustomArgumentResolvers(new AuthenticationPrincipalArgumentResolver())
			.build();
	}

	@Test
	@DisplayName("POST emergency-stop returns success response")
	void emergencyStop_success() throws Exception {
		when(tabletRequestFacade.emergencyStop(eq("TAB-05"), any()))
			.thenReturn(new EmergencyStopResponse(
				5008L,
				"ROBOT-01",
				"CANCELED",
				RobotControlDispatchService.SAFETY_STOP_TASK_STATUS,
				RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE,
				RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON,
				OffsetDateTime.parse("2026-05-05T16:30:00+09:00")
			));

		mockMvc.perform(post("/api/v1/tablets/TAB-05/emergency-stop")
				.with(authentication(authenticationToken())))
			.andExpect(status().isOk())
			.andExpect(jsonPath("$.success").value(true))
			.andExpect(jsonPath("$.data.missionId").value(5008))
			.andExpect(jsonPath("$.data.robotId").value("ROBOT-01"))
			.andExpect(jsonPath("$.data.missionStatus").value("CANCELED"))
			.andExpect(jsonPath("$.data.taskStatus").value(RobotControlDispatchService.SAFETY_STOP_TASK_STATUS))
			.andExpect(jsonPath("$.data.errorCode").value(RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE))
			.andExpect(jsonPath("$.data.failReason").value(RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON));

		verify(tabletRequestFacade).emergencyStop(eq("TAB-05"), any());
	}

	@Test
	@DisplayName("POST emergency-stop maps BusinessException through global handler")
	void emergencyStop_businessException() throws Exception {
		when(tabletRequestFacade.emergencyStop(eq("TAB-05"), any()))
			.thenThrow(new BusinessException(RequestErrorCode.ACTIVE_MISSION_NOT_FOUND));

		mockMvc.perform(post("/api/v1/tablets/TAB-05/emergency-stop")
				.with(authentication(authenticationToken())))
			.andExpect(status().isNotFound())
			.andExpect(jsonPath("$.code").value("MISSION_404_ACTIVE_NOT_FOUND"));
	}

	@Test
	@DisplayName("POST return-home returns success response")
	void returnHome_success() throws Exception {
		when(tabletRequestFacade.returnHome(eq("TAB-05"), any(), any()))
			.thenReturn(new ReturnHomeResponse(
				5010L,
				7010L,
				"ROBOT-01",
				"IN_PROGRESS",
				"RECEIVED",
				"ctrl-return-home",
				OffsetDateTime.parse("2026-05-05T16:31:00+09:00")
			));

		mockMvc.perform(post("/api/v1/tablets/TAB-05/return-home")
				.with(authentication(authenticationToken())))
			.andExpect(status().isOk())
			.andExpect(jsonPath("$.success").value(true))
			.andExpect(jsonPath("$.data.missionId").value(5010))
			.andExpect(jsonPath("$.data.requestId").value(7010))
			.andExpect(jsonPath("$.data.robotId").value("ROBOT-01"))
			.andExpect(jsonPath("$.data.missionStatus").value("IN_PROGRESS"))
			.andExpect(jsonPath("$.data.taskStatus").value("RECEIVED"))
			.andExpect(jsonPath("$.data.controlRequestId").value("ctrl-return-home"));

		verify(tabletRequestFacade).returnHome(eq("TAB-05"), any(), any());
	}

	@Test
	@DisplayName("POST return-home maps forbidden tablet access through global handler")
	void returnHome_forbiddenTablet_returns403() throws Exception {
		when(tabletRequestFacade.returnHome(eq("TAB-05"), any(), any()))
			.thenThrow(new BusinessException(com.armi.project.domain.tablet.exception.TabletErrorCode.TABLET_ACCESS_DENIED));

		mockMvc.perform(post("/api/v1/tablets/TAB-05/return-home")
				.with(authentication(authenticationToken())))
			.andExpect(status().isForbidden())
			.andExpect(jsonPath("$.code").value("TABLET_403_ACCESS_DENIED"));
	}

	@Test
	@DisplayName("POST return-home maps missing robot to global handler")
	void returnHome_robotMissing_fails() throws Exception {
		when(tabletRequestFacade.returnHome(eq("TAB-05"), any(), any()))
			.thenThrow(new BusinessException(RequestErrorCode.ROBOT_ID_NOT_FOUND));

		mockMvc.perform(post("/api/v1/tablets/TAB-05/return-home")
				.with(authentication(authenticationToken())))
			.andExpect(status().isNotFound())
			.andExpect(jsonPath("$.code").value("ROBOT_404_NOT_FOUND"));
	}

	@Test
	@DisplayName("POST return-home maps Control PC disconnected to global handler")
	void returnHome_controlPcDisconnected_fails() throws Exception {
		when(tabletRequestFacade.returnHome(eq("TAB-05"), any(), any()))
			.thenThrow(new BusinessException(RequestErrorCode.CONTROL_PC_REQUEST_FAILED));

		mockMvc.perform(post("/api/v1/tablets/TAB-05/return-home")
				.with(authentication(authenticationToken())))
			.andExpect(status().isServiceUnavailable())
			.andExpect(jsonPath("$.code").value("CONTROL_PC_503_REQUEST_FAILED"));
	}

	@Test
	@DisplayName("POST quick-actions put-back returns success response")
	void putBackQuickItem_success() throws Exception {
		when(tabletRequestFacade.putBackQuickItem(eq("TAB-05"), any(), any()))
			.thenReturn(new QuickPutBackResponse(
				5011L,
				7011L,
				11011L,
				"ROBOT-01",
				QuickPutBackItemCode.CELL_PHONE,
				"cell_phone",
				"IN_PROGRESS",
				"RECEIVED",
				"ctrl-put-back",
				OffsetDateTime.parse("2026-05-18T16:31:00+09:00")
			));

		mockMvc.perform(post("/api/v1/tablets/TAB-05/quick-actions/put-back")
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{
					  "itemCode": "CELL_PHONE",
					  "reason": "quick button"
					}
					""")
				.with(authentication(authenticationToken())))
			.andExpect(status().isOk())
			.andExpect(jsonPath("$.success").value(true))
			.andExpect(jsonPath("$.data.missionId").value(5011))
			.andExpect(jsonPath("$.data.requestId").value(7011))
			.andExpect(jsonPath("$.data.chatMessageId").value(11011))
			.andExpect(jsonPath("$.data.robotId").value("ROBOT-01"))
			.andExpect(jsonPath("$.data.itemCode").value("CELL_PHONE"))
			.andExpect(jsonPath("$.data.targetItem").value("cell_phone"))
			.andExpect(jsonPath("$.data.taskStatus").value("RECEIVED"))
			.andExpect(jsonPath("$.data.controlRequestId").value("ctrl-put-back"));

		verify(tabletRequestFacade).putBackQuickItem(eq("TAB-05"), any(), any());
	}

	@Test
	@DisplayName("POST quick-actions put-back rejects null itemCode")
	void putBackQuickItem_nullItemCode_returns400() throws Exception {
		mockMvc.perform(post("/api/v1/tablets/TAB-05/quick-actions/put-back")
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{
					  "itemCode": null,
					  "reason": "quick button"
					}
					""")
			.with(authentication(authenticationToken())))
		.andExpect(status().isBadRequest())
			.andExpect(jsonPath("$.code").value("COMMON_400"));
	}

	@Test
	@DisplayName("POST quick-actions put-back rejects unsupported itemCode")
	void putBackQuickItem_unsupportedItemCode_returns400() throws Exception {
		mockMvc.perform(post("/api/v1/tablets/TAB-05/quick-actions/put-back")
				.contentType(MediaType.APPLICATION_JSON)
				.content("""
					{
					  "itemCode": "WATER",
					  "reason": "quick button"
					}
					""")
			.with(authentication(authenticationToken())))
		.andExpect(status().isBadRequest())
			.andExpect(jsonPath("$.code").value("COMMON_400_BODY"));
	}

	private UsernamePasswordAuthenticationToken authenticationToken() {
		return new UsernamePasswordAuthenticationToken(
			new JwtAuthenticationPrincipal("TAB-05", TokenType.TABLET, "TAB-05", 101L, 12L, null, null, null, null),
			null
		);
	}
}
