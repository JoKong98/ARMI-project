package com.armi.project.common.security.blacklist;

public interface StaffTokenBlacklistStore {

	void add(String jti, long remainingSeconds);

	boolean isBlacklisted(String jti);
}
