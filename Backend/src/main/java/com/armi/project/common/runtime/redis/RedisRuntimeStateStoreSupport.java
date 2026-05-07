package com.armi.project.common.runtime.redis;

import java.time.Duration;

import org.springframework.data.redis.core.StringRedisTemplate;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

abstract class RedisRuntimeStateStoreSupport {

	private final StringRedisTemplate redisTemplate;
	private final ObjectMapper objectMapper;

	protected RedisRuntimeStateStoreSupport(StringRedisTemplate redisTemplate, ObjectMapper objectMapper) {
		this.redisTemplate = redisTemplate;
		this.objectMapper = objectMapper;
	}

	protected <T> T read(String key, Class<T> type) {
		String json = redisTemplate.opsForValue().get(key);
		if (json == null || json.isBlank()) {
			return null;
		}
		try {
			return objectMapper.readValue(json, type);
		} catch (JsonProcessingException e) {
			throw new IllegalStateException("Redis runtime state 역직렬화에 실패했습니다: " + key, e);
		}
	}

	protected void write(String key, Object state) {
		write(key, state, null);
	}

	protected void write(String key, Object state, Duration ttl) {
		try {
			String json = objectMapper.writeValueAsString(state);
			if (ttl == null) {
				redisTemplate.opsForValue().set(key, json);
			} else {
				redisTemplate.opsForValue().set(key, json, ttl);
			}
		} catch (JsonProcessingException e) {
			throw new IllegalStateException("Redis runtime state 직렬화에 실패했습니다: " + key, e);
		}
	}
}
