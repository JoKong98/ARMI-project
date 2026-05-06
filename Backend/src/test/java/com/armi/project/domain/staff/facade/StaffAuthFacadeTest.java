package com.armi.project.domain.staff.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Instant;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.security.crypto.password.PasswordEncoder;

import com.armi.project.common.security.blacklist.StaffTokenBlacklistStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.domain.staff.converter.StaffAuthConverter;
import com.armi.project.domain.staff.dto.response.StaffLogoutResponse;
import com.armi.project.domain.staff.service.StaffService;

@ExtendWith(MockitoExtension.class)
class StaffAuthFacadeTest {

	@Mock
	private StaffService staffService;

	@Mock
	private PasswordEncoder passwordEncoder;

	@Mock
	private JwtProvider jwtProvider;

	@Mock
	private ObjectProvider<StaffTokenBlacklistStore> blacklistStoreProvider;

	@Mock
	private StaffTokenBlacklistStore blacklistStore;

	@Test
	@DisplayName("Logout blacklists staff token for remaining token lifetime")
	void logout_blacklistsTokenForRemainingSeconds() {
		StaffAuthFacade facade = createFacade();
		JwtAuthenticationPrincipal principal = createStaffPrincipal(Instant.now().plusSeconds(10));
		when(blacklistStoreProvider.getIfAvailable()).thenReturn(blacklistStore);

		StaffLogoutResponse response = facade.logout(principal);

		ArgumentCaptor<Long> ttlCaptor = ArgumentCaptor.forClass(Long.class);
		verify(blacklistStore).add(org.mockito.ArgumentMatchers.eq("jti-1"), ttlCaptor.capture());
		assertThat(ttlCaptor.getValue()).isBetween(1L, 10L);
		assertThat(response.loggedOut()).isTrue();
	}

	@Test
	@DisplayName("Logout skips blacklist when staff token is already expired")
	void logout_expiredToken_skipsBlacklist() {
		StaffAuthFacade facade = createFacade();
		JwtAuthenticationPrincipal principal = createStaffPrincipal(Instant.now().minusSeconds(1));
		when(blacklistStoreProvider.getIfAvailable()).thenReturn(blacklistStore);

		StaffLogoutResponse response = facade.logout(principal);

		verify(blacklistStore, never()).add(org.mockito.ArgumentMatchers.any(), org.mockito.ArgumentMatchers.anyLong());
		assertThat(response.loggedOut()).isTrue();
	}

	private StaffAuthFacade createFacade() {
		return new StaffAuthFacade(
			staffService,
			passwordEncoder,
			jwtProvider,
			new StaffAuthConverter(),
			blacklistStoreProvider
		);
	}

	private JwtAuthenticationPrincipal createStaffPrincipal(Instant expiresAt) {
		return new JwtAuthenticationPrincipal(
			"staff01",
			TokenType.STAFF,
			null,
			null,
			null,
			1L,
			"staff01",
			"NURSE",
			"jti-1",
			expiresAt
		);
	}
}
