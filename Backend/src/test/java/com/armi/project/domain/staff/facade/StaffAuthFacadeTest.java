package com.armi.project.domain.staff.facade;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.Instant;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.security.crypto.password.PasswordEncoder;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.security.blacklist.StaffTokenBlacklistStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.common.security.jwt.TokenType;
import com.armi.project.common.security.refresh.StaffRefreshTokenGenerator;
import com.armi.project.common.security.refresh.StaffRefreshTokenSession;
import com.armi.project.common.security.refresh.StaffRefreshTokenStore;
import com.armi.project.domain.staff.converter.StaffAuthConverter;
import com.armi.project.domain.staff.dto.request.StaffLoginRequest;
import com.armi.project.domain.staff.dto.request.StaffLogoutRequest;
import com.armi.project.domain.staff.dto.request.StaffRefreshRequest;
import com.armi.project.domain.staff.dto.response.StaffLoginResponse;
import com.armi.project.domain.staff.dto.response.StaffLogoutResponse;
import com.armi.project.domain.staff.entity.Staff;
import com.armi.project.domain.staff.entity.StaffRole;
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

	@Mock
	private ObjectProvider<StaffRefreshTokenStore> refreshTokenStoreProvider;

	@Mock
	private StaffRefreshTokenStore refreshTokenStore;

	@Mock
	private StaffRefreshTokenGenerator refreshTokenGenerator;

	@Test
	@DisplayName("Login issues access token and stores refresh token")
	void login_issuesAccessTokenAndStoresRefreshToken() {
		StaffAuthFacade facade = createFacade();
		Staff staff = createStaff();
		when(staffService.getByLoginId("staff01")).thenReturn(staff);
		when(passwordEncoder.matches("password", "encoded-password")).thenReturn(true);
		when(jwtProvider.issueStaffToken(1L, "staff01", "NURSE")).thenReturn("access-token");
		when(jwtProvider.getStaffExpirationSeconds()).thenReturn(3600L);
		when(jwtProvider.getStaffRefreshExpirationSeconds()).thenReturn(604800L);
		when(refreshTokenGenerator.generate()).thenReturn("refresh-token");
		when(refreshTokenStoreProvider.getIfAvailable()).thenReturn(refreshTokenStore);

		StaffLoginResponse response = facade.login(new StaffLoginRequest("staff01", "password"));

		verify(refreshTokenStore).save(
			eq("refresh-token"),
			eq(new StaffRefreshTokenSession(1L, "staff01", "NURSE")),
			eq(604800L)
		);
		assertThat(response.accessToken()).isEqualTo("access-token");
		assertThat(response.refreshToken()).isEqualTo("refresh-token");
		assertThat(response.expiresIn()).isEqualTo(3600L);
		assertThat(response.refreshExpiresIn()).isEqualTo(604800L);
		assertThat(response.staff().staffId()).isEqualTo(1L);
	}

	@Test
	@DisplayName("Refresh rotates refresh token and issues new access token")
	void refresh_rotatesRefreshTokenAndIssuesNewAccessToken() {
		StaffAuthFacade facade = createFacade();
		Staff staff = createStaff();
		StaffRefreshTokenSession session = new StaffRefreshTokenSession(1L, "staff01", "NURSE");
		when(refreshTokenStoreProvider.getIfAvailable()).thenReturn(refreshTokenStore);
		when(refreshTokenStore.findByToken("old-refresh-token")).thenReturn(Optional.of(session));
		when(staffService.getByLoginId("staff01")).thenReturn(staff);
		when(jwtProvider.issueStaffToken(1L, "staff01", "NURSE")).thenReturn("new-access-token");
		when(jwtProvider.getStaffExpirationSeconds()).thenReturn(3600L);
		when(jwtProvider.getStaffRefreshExpirationSeconds()).thenReturn(604800L);
		when(refreshTokenGenerator.generate()).thenReturn("new-refresh-token");

		StaffLoginResponse response = facade.refresh(new StaffRefreshRequest("old-refresh-token"));

		verify(refreshTokenStore).delete("old-refresh-token");
		verify(refreshTokenStore).save(
			eq("new-refresh-token"),
			eq(new StaffRefreshTokenSession(1L, "staff01", "NURSE")),
			eq(604800L)
		);
		assertThat(response.accessToken()).isEqualTo("new-access-token");
		assertThat(response.refreshToken()).isEqualTo("new-refresh-token");
	}

	@Test
	@DisplayName("Refresh throws when refresh token is invalid")
	void refresh_invalidRefreshToken_throwsBusinessException() {
		StaffAuthFacade facade = createFacade();
		when(refreshTokenStoreProvider.getIfAvailable()).thenReturn(refreshTokenStore);
		when(refreshTokenStore.findByToken("invalid-refresh-token")).thenReturn(Optional.empty());

		assertThatThrownBy(() -> facade.refresh(new StaffRefreshRequest("invalid-refresh-token")))
			.isInstanceOf(BusinessException.class);

		verify(refreshTokenStore, never()).delete(any());
		verify(refreshTokenStore, never()).save(any(), any(), org.mockito.ArgumentMatchers.anyLong());
	}

	@Test
	@DisplayName("Logout blacklists staff token for remaining token lifetime")
	void logout_blacklistsTokenForRemainingSeconds() {
		StaffAuthFacade facade = createFacade();
		JwtAuthenticationPrincipal principal = createStaffPrincipal(Instant.now().plusSeconds(10));
		when(blacklistStoreProvider.getIfAvailable()).thenReturn(blacklistStore);
		when(refreshTokenStoreProvider.getIfAvailable()).thenReturn(refreshTokenStore);

		StaffLogoutResponse response = facade.logout(principal, new StaffLogoutRequest("refresh-token"));

		ArgumentCaptor<Long> ttlCaptor = ArgumentCaptor.forClass(Long.class);
		verify(blacklistStore).add(org.mockito.ArgumentMatchers.eq("jti-1"), ttlCaptor.capture());
		assertThat(ttlCaptor.getValue()).isBetween(1L, 10L);
		assertThat(response.loggedOut()).isTrue();
	}

	@Test
	@DisplayName("Logout deletes refresh token when request contains refresh token")
	void logout_deletesRefreshTokenWhenProvided() {
		StaffAuthFacade facade = createFacade();
		JwtAuthenticationPrincipal principal = createStaffPrincipal(Instant.now().plusSeconds(10));
		when(blacklistStoreProvider.getIfAvailable()).thenReturn(blacklistStore);
		when(refreshTokenStoreProvider.getIfAvailable()).thenReturn(refreshTokenStore);

		StaffLogoutResponse response = facade.logout(principal, new StaffLogoutRequest("refresh-token"));

		verify(refreshTokenStore).delete("refresh-token");
		assertThat(response.loggedOut()).isTrue();
	}

	@Test
	@DisplayName("Logout skips blacklist when staff token is already expired")
	void logout_expiredToken_skipsBlacklist() {
		StaffAuthFacade facade = createFacade();
		JwtAuthenticationPrincipal principal = createStaffPrincipal(Instant.now().minusSeconds(1));
		when(blacklistStoreProvider.getIfAvailable()).thenReturn(blacklistStore);
		when(refreshTokenStoreProvider.getIfAvailable()).thenReturn(refreshTokenStore);

		StaffLogoutResponse response = facade.logout(principal, new StaffLogoutRequest("refresh-token"));

		verify(blacklistStore, never()).add(org.mockito.ArgumentMatchers.any(), org.mockito.ArgumentMatchers.anyLong());
		assertThat(response.loggedOut()).isTrue();
	}

	private StaffAuthFacade createFacade() {
		return new StaffAuthFacade(
			staffService,
			passwordEncoder,
			jwtProvider,
			new StaffAuthConverter(),
			blacklistStoreProvider,
			refreshTokenStoreProvider,
			refreshTokenGenerator
		);
	}

	private Staff createStaff() {
		Staff staff = Staff.create("staff01", "Kim Nurse", StaffRole.NURSE, "WARD", "encoded-password");
		setField(staff, "staffId", 1L);
		return staff;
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
