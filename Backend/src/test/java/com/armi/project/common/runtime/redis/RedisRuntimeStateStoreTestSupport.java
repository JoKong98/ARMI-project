package com.armi.project.common.runtime.redis;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.when;

import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;

abstract class RedisRuntimeStateStoreTestSupport {

	@Mock
	protected StringRedisTemplate redisTemplate;

	@Mock
	protected ValueOperations<String, String> valueOperations;

	protected ObjectMapper objectMapper;

	private AutoCloseable mocks;
	private final Map<String, String> values = new HashMap<>();
	private final Map<String, Duration> ttls = new HashMap<>();

	@BeforeEach
	void setUpRedisStoreSupport() {
		mocks = MockitoAnnotations.openMocks(this);
		objectMapper = JsonMapper.builder().findAndAddModules().build();
		when(redisTemplate.opsForValue()).thenReturn(valueOperations);
		when(valueOperations.get(anyString())).thenAnswer(invocation -> values.get(invocation.getArgument(0)));
		doAnswer(invocation -> {
			values.put(invocation.getArgument(0), invocation.getArgument(1));
			ttls.remove(invocation.getArgument(0));
			return null;
		}).when(valueOperations).set(anyString(), anyString());
		doAnswer(invocation -> {
			values.put(invocation.getArgument(0), invocation.getArgument(1));
			ttls.put(invocation.getArgument(0), invocation.getArgument(2));
			return null;
		}).when(valueOperations).set(anyString(), anyString(), any(Duration.class));
	}

	protected String raw(String key) {
		return values.get(key);
	}

	protected Duration ttl(String key) {
		return ttls.get(key);
	}
}
