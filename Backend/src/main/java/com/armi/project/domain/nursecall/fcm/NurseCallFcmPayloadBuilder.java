package com.armi.project.domain.nursecall.fcm;

import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.domain.nursecall.dto.projection.NurseCallFcmPayloadProjection;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;

@Component
public class NurseCallFcmPayloadBuilder {

	public static final String DEFAULT_REQUEST_TEXT = "간호사 호출 요청";

	public Map<String, String> build(NurseCallFcmPayloadProjection projection) {
		Map<String, String> payload = new LinkedHashMap<>();
		payload.put("nurseCallId", toString(projection.nurseCallId()));
		payload.put("priority", toString(projection.priority()));
		payload.put("patientName", toString(projection.patientName()));
		payload.put("roomCode", toString(projection.roomCode()));
		payload.put("bedNumber", toString(projection.bedNumber()));
		payload.put("requestText", resolveRequestText(projection.requestText()));
		payload.put("createdAt", toString(projection.createdAt()));
		return Map.copyOf(payload);
	}

	private String resolveRequestText(String requestText) {
		if (!StringUtils.hasText(requestText)) {
			return DEFAULT_REQUEST_TEXT;
		}
		return requestText;
	}

	private String toString(Object value) {
		if (value == null) {
			return "";
		}
		if (value instanceof NurseCallPriority priority) {
			return priority.name();
		}
		if (value instanceof OffsetDateTime dateTime) {
			return DateTimeFormatter.ISO_OFFSET_DATE_TIME.format(dateTime);
		}
		return String.valueOf(value);
	}
}
