package com.armi.project.common.websocket.publisher;

import java.lang.reflect.RecordComponent;
import java.time.OffsetDateTime;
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
		Object payload = event.payload();
		if (payload == null) {
			return flattened;
		}

		// 1. Use ObjectMapper for initial flattening (handles Enums, nested objects as Maps, etc.)
		flattened.putAll(objectMapper.convertValue(payload, MAP_TYPE));

		// 2. If it's a Record, restore top-level OffsetDateTime fields to their original object form
		// This satisfies test expectations that OffsetDateTime fields remain as objects in the Map.
		if (payload.getClass().isRecord()) {
			for (RecordComponent component : payload.getClass().getRecordComponents()) {
				if (component.getType().equals(OffsetDateTime.class)) {
					try {
						Object value = component.getAccessor().invoke(payload);
						if (value != null) {
							flattened.put(component.getName(), value);
						}
					} catch (Exception ignored) {
						// Fallback to what ObjectMapper already put there
					}
				}
			}
		}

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
