package com.armi.project.domain.patientinquiry.facade;

import java.time.OffsetDateTime;
import java.util.List;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Component;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.CommonErrorCode;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.patientinquiry.converter.PatientInquiryConverter;
import com.armi.project.domain.patientinquiry.dto.request.PatientInquiryMemoUpdateRequest;
import com.armi.project.domain.patientinquiry.dto.request.PatientInquiryStatusUpdateRequest;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListItemContext;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListResponse;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryMemoUpdateResponse;
import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryStatusUpdateResponse;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;
import com.armi.project.domain.patientinquiry.exception.PatientInquiryErrorCode;
import com.armi.project.domain.patientinquiry.service.PatientInquiryService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.staff.exception.StaffErrorCode;
import com.armi.project.realtime.event.InquiryEvent;
import com.armi.project.realtime.publisher.RealtimePublisher;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Slf4j
@Component
@RequiredArgsConstructor
public class StaffPatientInquiryFacade {

	private static final int DEFAULT_PAGE = 0;
	private static final int DEFAULT_SIZE = 20;

	private final PatientInquiryService patientInquiryService;
	private final PatientInquiryConverter patientInquiryConverter;
	private final MissionService missionService;
	private final SessionService sessionService;
	private final BedStationService bedStationService;
	private final RealtimePublisher realtimePublisher;

	public PatientInquiryListResponse getPatientInquiryList(
		String status,
		String category,
		Integer page,
		Integer size,
		JwtAuthenticationPrincipal principal
	) {
		validateStaffAccess(principal);

		InquiryStatus statusFilter = parseStatus(status);
		InquiryCategory categoryFilter = parseCategory(category);
		Pageable pageable = PageRequest.of(resolvePage(page), resolveSize(size));
		List<PatientInquiryListItemContext> contexts = patientInquiryService.getPatientInquiryList(
			statusFilter,
			categoryFilter,
			pageable
		);

		return patientInquiryConverter.toListResponse(contexts);
	}

	public PatientInquiryStatusUpdateResponse updatePatientInquiryStatus(
		Long patientInquiryId,
		PatientInquiryStatusUpdateRequest request,
		JwtAuthenticationPrincipal principal
	) {
		validateStaffAccess(principal);
		InquiryStatus status = parseRequiredStatus(request);
		PatientInquiry patientInquiry = patientInquiryService.updatePatientInquiryStatus(
			patientInquiryId,
			status,
			principal.staffId()
		);
		
		publishInquiryStatusChanged(patientInquiry);

		return patientInquiryConverter.toStatusUpdateResponse(patientInquiry);
	}

	private void publishInquiryStatusChanged(PatientInquiry patientInquiry) {
		try {
			Mission mission = missionService.getMission(patientInquiry.getMissionId());
			Session session = sessionService.getSession(mission.getSessionId());
			BedStationHomeContext bedContext = bedStationService.getHomeContextByTabletId(session.getTabletId());

			InquiryEvent inquiryEvent = new InquiryEvent(
				WebSocketEventType.INQUIRY_STATUS_CHANGED.name(),
				session.getTabletId(),
				patientInquiry.getPatientInquiryId(),
				patientInquiry.getPatientId(),
				bedContext.bedStationId(),
				bedContext.roomCode(),
				patientInquiry.getContent(),
				patientInquiry.getCategory(),
				patientInquiry.getInquiryStatus(),
				patientInquiry.getResolvedBy(),
				patientInquiry.getResolvedAt(),
				patientInquiry.getCreatedAt(),
				OffsetDateTime.now(), // updatedAt
				"문의 상태가 변경되었습니다."
			);
			realtimePublisher.publishInquiryEvent(inquiryEvent);
		} catch (RuntimeException e) {
			log.warn("Failed to publish inquiry status changed event. patientInquiryId={}", patientInquiry.getPatientInquiryId(), e);
		}
	}

	public PatientInquiryMemoUpdateResponse updatePatientInquiryMemo(
		Long patientInquiryId,
		PatientInquiryMemoUpdateRequest request,
		JwtAuthenticationPrincipal principal
	) {
		validateStaffAccess(principal);
		PatientInquiry patientInquiry = patientInquiryService.updatePatientInquiryMemo(
			patientInquiryId,
			request == null ? null : request.memoText()
		);
		return patientInquiryConverter.toMemoUpdateResponse(patientInquiry);
	}

	private void validateStaffAccess(JwtAuthenticationPrincipal principal) {
		if (principal == null || principal.tokenType() != TokenType.STAFF || principal.staffId() == null) {
			throw new BusinessException(StaffErrorCode.STAFF_ACCESS_DENIED);
		}
	}

	private InquiryStatus parseStatus(String status) {
		if (status == null || status.isBlank()) {
			return null;
		}
		try {
			return InquiryStatus.valueOf(status);
		} catch (IllegalArgumentException e) {
			throw new BusinessException(PatientInquiryErrorCode.INVALID_STATUS);
		}
	}

	private InquiryStatus parseRequiredStatus(PatientInquiryStatusUpdateRequest request) {
		if (request == null || request.inquiryStatus() == null || request.inquiryStatus().isBlank()) {
			throw new BusinessException(PatientInquiryErrorCode.INVALID_STATUS);
		}
		return parseStatus(request.inquiryStatus());
	}

	private InquiryCategory parseCategory(String category) {
		if (category == null || category.isBlank()) {
			return null;
		}
		try {
			return InquiryCategory.valueOf(category);
		} catch (IllegalArgumentException e) {
			throw new BusinessException(PatientInquiryErrorCode.INVALID_CATEGORY);
		}
	}

	private int resolvePage(Integer page) {
		if (page == null) {
			return DEFAULT_PAGE;
		}
		if (page < 0) {
			throw new BusinessException(CommonErrorCode.INVALID_INPUT_VALUE);
		}
		return page;
	}

	private int resolveSize(Integer size) {
		if (size == null) {
			return DEFAULT_SIZE;
		}
		if (size <= 0) {
			throw new BusinessException(CommonErrorCode.INVALID_INPUT_VALUE);
		}
		return size;
	}
}
