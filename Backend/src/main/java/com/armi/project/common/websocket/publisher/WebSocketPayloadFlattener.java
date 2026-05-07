package com.armi.project.common.websocket.publisher;

import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.stereotype.Component;

import com.armi.project.common.websocket.dto.WebSocketEvent;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class WebSocketPayloadFlattener {

	private static final String TYPE = "type";
	private static final String EVENT_TYPE = "eventType";
	private static final String PAYLOAD = "payload";
	private static final String DATA = "data";
	private static final String EVENT_ID = "eventId";
	private static final String OCCURRED_AT = "occurredAt";
	private static final TypeReference<LinkedHashMap<String, Object>> MAP_TYPE = new TypeReference<>() {
	};

	private final ObjectMapper objectMapper;

	public Map<String, Object> flatten(WebSocketEvent<?> event) {
		LinkedHashMap<String, Object> flattened = new LinkedHashMap<>();
		if (event == null || event.eventType() == null) {
			return flattened;
		}

		flattened.put(TYPE, event.eventType().name());
		if (event.payload() == null) {
			return flattened;
		}

		flattened.putAll(objectMapper.convertValue(event.payload(), MAP_TYPE));
		flattened.remove(EVENT_TYPE);
		flattened.remove(PAYLOAD);
		flattened.remove(DATA);
		flattened.remove(EVENT_ID);
		flattened.remove(OCCURRED_AT);
		flattened.remove(TYPE);
		flattened.put(TYPE, event.eventType().name());
		return flattened;
	}
}
