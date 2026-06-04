package com.armi.project.common.security.internalapi;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.List;

import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.InsufficientAuthenticationException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.WebAuthenticationDetailsSource;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import com.armi.project.agent.config.AgentProperties;
import com.armi.project.common.config.JsonAuthenticationEntryPoint;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class InternalApiAuthenticationFilter extends OncePerRequestFilter {

	private static final String ROLE_PREFIX = "ROLE_";
	private static final String INVALID_INTERNAL_TOKEN_MESSAGE = "Invalid internal API token";

	private final RequestMatcher agentToolPathMatcher = new AntPathRequestMatcher(
		InternalApiConstants.AGENT_TOOL_PATH_PATTERN
	);
	private final RequestMatcher agentMemoryPathMatcher = new AntPathRequestMatcher(
		InternalApiConstants.AGENT_MEMORY_PATH_PATTERN
	);
	private final RequestMatcher sessionMemorySyncPathMatcher = new AntPathRequestMatcher(
		InternalApiConstants.SESSION_MEMORY_SYNC_PATH_PATTERN
	);
	private final AgentProperties agentProperties;
	private final JsonAuthenticationEntryPoint authenticationEntryPoint;

	@Override
	protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain filterChain)
			throws ServletException, IOException {
		if (!agentToolPathMatcher.matches(request) && !agentMemoryPathMatcher.matches(request) && !sessionMemorySyncPathMatcher.matches(request)) {
			filterChain.doFilter(request, response);
			return;
		}

		String token = request.getHeader(InternalApiConstants.HEADER_NAME);
		if (token == null) {
			SecurityContextHolder.clearContext();
			authenticationEntryPoint.commence(
				request,
				response,
				new InsufficientAuthenticationException("Missing " + InternalApiConstants.HEADER_NAME + " header")
			);
			return;
		}

		if (!isValidToken(token)) {
			SecurityContextHolder.clearContext();
			authenticationEntryPoint.commence(
				request,
				response,
				new BadCredentialsException(INVALID_INTERNAL_TOKEN_MESSAGE)
			);
			return;
		}

		UsernamePasswordAuthenticationToken authentication = new UsernamePasswordAuthenticationToken(
			InternalApiConstants.ROLE_NAME,
			null,
			List.of(new SimpleGrantedAuthority(ROLE_PREFIX + InternalApiConstants.ROLE_NAME))
		);
		authentication.setDetails(new WebAuthenticationDetailsSource().buildDetails(request));
		SecurityContextHolder.getContext().setAuthentication(authentication);
		filterChain.doFilter(request, response);
	}

	private boolean isValidToken(String token) {
		String expectedToken = agentProperties.inboundToken();
		if (expectedToken == null || expectedToken.isBlank()) {
			return false;
		}
		return MessageDigest.isEqual(
			token.getBytes(StandardCharsets.UTF_8),
			expectedToken.getBytes(StandardCharsets.UTF_8)
		);
	}
}
