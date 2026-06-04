package com.armi.project.common.config;

import com.armi.project.common.security.jwt.JwtProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties({JwtProperties.class, TabletSetupProperties.class})
public class JwtConfig {
}
