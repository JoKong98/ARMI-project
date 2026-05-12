package com.armi.project.common.security.refresh;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;

@ExtendWith(MockitoExtension.class)
class RedisStaffRefreshTokenStoreTest {

	@Mock
	private StringRedisTemplate redisTemplate;

	@Mock
	private ValueOperations<String, String> valueOperations;

	private final Map<String, String> values = new HashMap<>();
	private final Map<String, Duration> ttls = new HashMap<>();

	private RedisStaffRefreshTokenStore store;

	@BeforeEach
	void setUp() {
		ObjectMapper objectMapper = JsonMapper.builder().findAndAddModules().build();
		store = new RedisStaffRefreshTokenStore(redisTemplate, objectMapper);

		when(redisTemplate.opsForValue()).thenReturn(valueOperations);
		lenient().when(valueOperations.get(anyString())).thenAnswer(invocation -> values.get(invocation.getArgument(0)));
		lenient().when(valueOperations.getAndDelete(anyString())).thenAnswer(invocation -> {
			String key = invocation.getArgument(0);
			ttls.remove(key);
			return values.remove(key);
		});
		doAnswer(invocation -> {
			values.put(invocation.getArgument(0), invocation.getArgument(1));
			ttls.put(invocation.getArgument(0), invocation.getArgument(2));
			return null;
		}).when(valueOperations).set(anyString(), anyString(), any(Duration.class));
	}

	@Test
	@DisplayName("Staff refresh token session is stored by hashed token key with TTL")
	void save_storesHashedTokenKeyWithTtl() {
		StaffRefreshTokenSession session = new StaffRefreshTokenSession(1L, "staff01", "NURSE");

		store.save("refresh-token", session, 604800L);

		String key = onlyKey();
		assertThat(key).startsWith("staff_auth:refresh:");
		assertThat(key).doesNotContain("refresh-token");
		assertThat(values.get(key)).contains("\"staffId\":1", "\"loginId\":\"staff01\"", "\"staffRole\":\"NURSE\"");
		assertThat(ttls.get(key)).isEqualTo(Duration.ofSeconds(604800L));
	}

	@Test
	@DisplayName("Staff refresh token session can be found by refresh token")
	void findByToken_returnsStoredSession() {
		StaffRefreshTokenSession session = new StaffRefreshTokenSession(1L, "staff01", "NURSE");
		store.save("refresh-token", session, 604800L);

		StaffRefreshTokenSession result = store.findByToken("refresh-token").orElseThrow();

		assertThat(result.staffId()).isEqualTo(1L);
		assertThat(result.loginId()).isEqualTo("staff01");
		assertThat(result.staffRole()).isEqualTo("NURSE");
	}

	@Test
	@DisplayName("Staff refresh token consume atomically returns and removes session")
	void consume_returnsStoredSessionAndRemovesKey() {
		StaffRefreshTokenSession session = new StaffRefreshTokenSession(1L, "staff01", "NURSE");
		store.save("refresh-token", session, 604800L);
		String key = onlyKey();

		StaffRefreshTokenSession result = store.consume("refresh-token").orElseThrow();

		assertThat(result.staffId()).isEqualTo(1L);
		assertThat(result.loginId()).isEqualTo("staff01");
		assertThat(result.staffRole()).isEqualTo("NURSE");
		assertThat(values).doesNotContainKey(key);
		assertThat(ttls).doesNotContainKey(key);
	}

	@Test
	@DisplayName("Staff refresh token delete removes hashed token key")
	void delete_removesHashedTokenKey() {
		store.save("refresh-token", new StaffRefreshTokenSession(1L, "staff01", "NURSE"), 604800L);
		String key = onlyKey();

		store.delete("refresh-token");

		ArgumentCaptor<String> keyCaptor = ArgumentCaptor.forClass(String.class);
		verify(redisTemplate).delete(keyCaptor.capture());
		assertThat(keyCaptor.getValue()).isEqualTo(key);
	}

	private String onlyKey() {
		assertThat(values).hasSize(1);
		return values.keySet().iterator().next();
	}
}
