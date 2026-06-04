package com.armi.project.domain.request.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.armi.project.common.response.ApiResponse;
import com.armi.project.domain.request.dto.response.RequestStatusResponse;
import com.armi.project.domain.request.facade.RequestStatusFacade;

import lombok.RequiredArgsConstructor;

@RestController
@RequiredArgsConstructor
@RequestMapping("/api/v1/requests")
public class RequestStatusController {

	private final RequestStatusFacade requestStatusFacade;

	@GetMapping("/{requestId}")
	public ResponseEntity<ApiResponse<RequestStatusResponse>> getRequestStatus(@PathVariable Long requestId) {
		return ResponseEntity.ok(ApiResponse.success(requestStatusFacade.getRequestStatus(requestId)));
	}
}
