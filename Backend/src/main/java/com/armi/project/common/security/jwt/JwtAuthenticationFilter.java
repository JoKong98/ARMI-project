package com.armi.project.common.security.jwt;

import com.armi.project.common.config.JsonAuthenticationEntryPoint;
import com.armi.project.common.exception.BusinessException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.WebAuthenticationDetailsSource;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

@Component
@RequiredArgsConstructor
public class JwtAuthenticationFilter extends OncePerRequestFilter {

	private static final String AUTHORIZATION_HEADER = "Authorization";
	private static final String BEARER_PREFIX = JwtConstants.BEARER_PREFIX;
	private static final String ROLE_PREFIX = "ROLE_";

	private final JwtProvider jwtProvider;
	private final JsonAuthenticationEntryPoint authenticationEntryPoint;

	@Override
	protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain filterChain)
			throws ServletException, IOException {
		String bearerToken = request.getHeader(AUTHORIZATION_HEADER);
		if (bearerToken == null || !bearerToken.startsWith(BEARER_PREFIX)) {
			filterChain.doFilter(request, response);
			return;
		}

		try {
			JwtClaims claims = jwtProvider.validateToken(bearerToken.substring(BEARER_PREFIX.length()));
			JwtAuthenticationPrincipal principal = JwtAuthenticationPrincipal.from(claims);
			UsernamePasswordAuthenticationToken authentication = new UsernamePasswordAuthenticationToken(
				principal,
				null,
				toAuthorities(principal)
			);
			authentication.setDetails(new WebAuthenticationDetailsSource().buildDetails(request));
			SecurityContextHolder.getContext().setAuthentication(authentication);
			filterChain.doFilter(request, response);
		} catch (BusinessException ex) {
			SecurityContextHolder.clearContext();
			authenticationEntryPoint.commence(request, response, new BadCredentialsException(ex.getMessage(), ex));
		}
	}

	private List<SimpleGrantedAuthority> toAuthorities(JwtAuthenticationPrincipal principal) {
		List<SimpleGrantedAuthority> authorities = new ArrayList<>();
		authorities.add(new SimpleGrantedAuthority(ROLE_PREFIX + principal.tokenType().name()));

		if (principal.tokenType() == TokenType.STAFF && principal.staffRole() != null) {
			authorities.add(new SimpleGrantedAuthority(ROLE_PREFIX + principal.staffRole()));
		}
		return authorities;
	}
}
