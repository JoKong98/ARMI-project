package com.armi.project.common.config;

import com.armi.project.common.security.jwt.JwtAuthenticationFilter;
import com.armi.project.common.security.internalapi.InternalApiAuthenticationFilter;
import com.armi.project.common.security.internalapi.InternalApiConstants;
import lombok.RequiredArgsConstructor;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;
import org.springframework.web.cors.CorsConfigurationSource;

@Configuration
@RequiredArgsConstructor
@EnableConfigurationProperties(SecurityProperties.class)
public class SecurityConfig {

	private final SecurityProperties securityProperties;
	private final CorsConfigurationSource corsConfigurationSource;
	private final JsonAuthenticationEntryPoint authenticationEntryPoint;
	private final JsonAccessDeniedHandler accessDeniedHandler;
	private final JwtAuthenticationFilter jwtAuthenticationFilter;
	private final InternalApiAuthenticationFilter internalApiAuthenticationFilter;

	@Bean
	public PasswordEncoder passwordEncoder() {
		return PasswordEncoderFactories.createDelegatingPasswordEncoder();
	}

	@Bean
	public SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
		RequestMatcher[] publicPathMatchers = securityProperties.publicPaths().stream()
			.map(AntPathRequestMatcher::new)
			.toArray(RequestMatcher[]::new);

		http
			.cors(cors -> cors.configurationSource(corsConfigurationSource))
			.csrf(AbstractHttpConfigurer::disable)
			.formLogin(AbstractHttpConfigurer::disable)
			.httpBasic(AbstractHttpConfigurer::disable)
			.logout(AbstractHttpConfigurer::disable)
			.sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
			.authorizeHttpRequests(auth -> {
				if (publicPathMatchers.length > 0) {
					auth.requestMatchers(publicPathMatchers).permitAll();
				}
				auth.requestMatchers("/ws", "/ws/**").permitAll();
				auth.requestMatchers(InternalApiConstants.AGENT_TOOL_PATH_PATTERN)
					.hasRole(InternalApiConstants.ROLE_NAME);
				auth.requestMatchers(InternalApiConstants.AGENT_MEMORY_PATH_PATTERN)
					.hasRole(InternalApiConstants.ROLE_NAME);
				auth.requestMatchers(InternalApiConstants.SESSION_MEMORY_SYNC_PATH_PATTERN)
					.hasRole(InternalApiConstants.ROLE_NAME);
				auth.requestMatchers("/api/v1/staff/**").hasRole("STAFF");
				auth.requestMatchers("/api/v1/tablets/**").hasRole("TABLET");
				auth.requestMatchers("/api/v1/requests/**").hasRole("TABLET");
				auth.anyRequest().authenticated();
			})
			.exceptionHandling(handling -> handling
				.authenticationEntryPoint(authenticationEntryPoint)
				.accessDeniedHandler(accessDeniedHandler)
			)
			.addFilterBefore(jwtAuthenticationFilter, UsernamePasswordAuthenticationFilter.class)
			.addFilterAfter(internalApiAuthenticationFilter, JwtAuthenticationFilter.class);

		return http.build();
	}
}
