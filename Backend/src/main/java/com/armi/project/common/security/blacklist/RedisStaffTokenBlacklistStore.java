package com.armi.project.common.security.blacklist;

import java.time.Duration;

import org.springframework.boot.autoconfigure.condition.ConditionalOnBean;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnBean(StringRedisTemplate.class)
public class RedisStaffTokenBlacklistStore implements StaffTokenBlacklistStore {

	private static final String KEY_PREFIX = "staff_auth:blacklist:";

	private final StringRedisTemplate redisTemplate;

	public RedisStaffTokenBlacklistStore(StringRedisTemplate redisTemplate) {
		this.redisTemplate = redisTemplate;
	}

	@Override
	public void add(String jti, long remainingSeconds) {
		redisTemplate.opsForValue().set(KEY_PREFIX + jti, "logout", Duration.ofSeconds(remainingSeconds));
	}

	@Override
	public boolean isBlacklisted(String jti) {
		return Boolean.TRUE.equals(redisTemplate.hasKey(KEY_PREFIX + jti));
	}
}
