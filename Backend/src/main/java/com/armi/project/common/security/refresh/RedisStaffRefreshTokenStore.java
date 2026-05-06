package com.armi.project.common.security.refresh;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.HexFormat;
import java.util.Objects;
import java.util.Optional;

import org.springframework.boot.autoconfigure.condition.ConditionalOnBean;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

@Component
@ConditionalOnBean(StringRedisTemplate.class)
public class RedisStaffRefreshTokenStore implements StaffRefreshTokenStore {

	private static final String KEY_PREFIX = "staff_auth:refresh:";

	private final StringRedisTemplate redisTemplate;
	private final ObjectMapper objectMapper;

	public RedisStaffRefreshTokenStore(StringRedisTemplate redisTemplate, ObjectMapper objectMapper) {
		this.redisTemplate = redisTemplate;
		this.objectMapper = objectMapper;
	}

	@Override
	public void save(String refreshToken, StaffRefreshTokenSession session, long expirationSeconds) {
		Objects.requireNonNull(refreshToken, "refreshToken must not be null");
		Objects.requireNonNull(session, "session must not be null");

		try {
			String json = objectMapper.writeValueAsString(session);
			redisTemplate.opsForValue().set(key(refreshToken), json, Duration.ofSeconds(expirationSeconds));
		} catch (JsonProcessingException e) {
			throw new IllegalStateException("Failed to serialize staff refresh token session", e);
		}
	}

	@Override
	public Optional<StaffRefreshTokenSession> findByToken(String refreshToken) {
		Objects.requireNonNull(refreshToken, "refreshToken must not be null");

		String json = redisTemplate.opsForValue().get(key(refreshToken));
		return deserialize(json);
	}

	@Override
	public Optional<StaffRefreshTokenSession> consume(String refreshToken) {
		Objects.requireNonNull(refreshToken, "refreshToken must not be null");

		String json = redisTemplate.opsForValue().getAndDelete(key(refreshToken));
		return deserialize(json);
	}

	@Override
	public void delete(String refreshToken) {
		Objects.requireNonNull(refreshToken, "refreshToken must not be null");

		redisTemplate.delete(key(refreshToken));
	}

	private Optional<StaffRefreshTokenSession> deserialize(String json) {
		if (json == null) {
			return Optional.empty();
		}
		try {
			return Optional.of(objectMapper.readValue(json, StaffRefreshTokenSession.class));
		} catch (JsonProcessingException e) {
			throw new IllegalStateException("Failed to deserialize staff refresh token session", e);
		}
	}

	private String key(String refreshToken) {
		return KEY_PREFIX + hash(refreshToken);
	}

	private String hash(String refreshToken) {
		try {
			MessageDigest digest = MessageDigest.getInstance("SHA-256");
			byte[] hash = digest.digest(refreshToken.getBytes(StandardCharsets.UTF_8));
			return HexFormat.of().formatHex(hash);
		} catch (NoSuchAlgorithmException e) {
			throw new IllegalStateException("SHA-256 algorithm is not available", e);
		}
	}
}
