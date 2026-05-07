package com.armi.project.common.security.refresh;

import java.util.Optional;

public interface StaffRefreshTokenStore {

	void save(String refreshToken, StaffRefreshTokenSession session, long expirationSeconds);

	Optional<StaffRefreshTokenSession> findByToken(String refreshToken);

	Optional<StaffRefreshTokenSession> consume(String refreshToken);

	void delete(String refreshToken);
}
