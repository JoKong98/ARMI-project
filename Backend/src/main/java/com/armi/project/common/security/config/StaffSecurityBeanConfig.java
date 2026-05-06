package com.armi.project.common.security.config;

import com.armi.project.common.security.blacklist.RedisStaffTokenBlacklistStore;
import com.armi.project.common.security.blacklist.StaffTokenBlacklistStore;
import com.armi.project.common.security.refresh.RedisStaffRefreshTokenStore;
import com.armi.project.common.security.refresh.StaffRefreshTokenStore;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.boot.autoconfigure.condition.ConditionalOnBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.core.StringRedisTemplate;

@Configuration
public class StaffSecurityBeanConfig {

	@Bean
	@ConditionalOnBean(StringRedisTemplate.class)
	public StaffRefreshTokenStore staffRefreshTokenStore(StringRedisTemplate redisTemplate, ObjectMapper objectMapper) {
		return new RedisStaffRefreshTokenStore(redisTemplate, objectMapper);
	}

	@Bean
	@ConditionalOnBean(StringRedisTemplate.class)
	public StaffTokenBlacklistStore staffTokenBlacklistStore(StringRedisTemplate redisTemplate) {
		return new RedisStaffTokenBlacklistStore(redisTemplate);
	}
}
