package com.armi.project.controlpc.store;

import java.time.Duration;
import java.util.Optional;

import org.springframework.boot.autoconfigure.condition.ConditionalOnBean;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import com.armi.project.controlpc.dto.ControlRequestMapEntry;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

@Component
@ConditionalOnBean(StringRedisTemplate.class)
public class RedisControlRequestMapStore implements ControlRequestMapStore {

	private static final String KEY_PREFIX = "control_request_map:";
	private static final Duration TTL = Duration.ofHours(2);

	private final StringRedisTemplate redisTemplate;
	private final ObjectMapper objectMapper;

	public RedisControlRequestMapStore(StringRedisTemplate redisTemplate, ObjectMapper objectMapper) {
		this.redisTemplate = redisTemplate;
		this.objectMapper = objectMapper;
	}

	@Override
	public void save(ControlRequestMapEntry entry) {
		if (!StringUtils.hasText(entry.controlRequestId())) {
			return;
		}
		try {
			String json = objectMapper.writeValueAsString(entry);
			redisTemplate.opsForValue().set(key(entry.controlRequestId()), json, TTL);
		} catch (JsonProcessingException e) {
			throw new IllegalStateException("ControlRequestMapEntry 직렬화 실패: " + entry.controlRequestId(), e);
		}
	}

	@Override
	public Optional<ControlRequestMapEntry> findByControlRequestId(String controlRequestId) {
		if (!StringUtils.hasText(controlRequestId)) {
			return Optional.empty();
		}
		String json = redisTemplate.opsForValue().get(key(controlRequestId));
		if (json == null || json.isBlank()) {
			return Optional.empty();
		}
		try {
			return Optional.of(objectMapper.readValue(json, ControlRequestMapEntry.class));
		} catch (JsonProcessingException e) {
			throw new IllegalStateException("ControlRequestMapEntry 역직렬화 실패: " + controlRequestId, e);
		}
	}

	private String key(String controlRequestId) {
		return KEY_PREFIX + controlRequestId;
	}
}
