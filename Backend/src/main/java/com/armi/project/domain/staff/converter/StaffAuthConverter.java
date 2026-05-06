package com.armi.project.domain.staff.converter;

import org.springframework.stereotype.Component;

import com.armi.project.domain.staff.dto.response.StaffLoginResponse;
import com.armi.project.domain.staff.dto.response.StaffLogoutResponse;
import com.armi.project.domain.staff.entity.Staff;

@Component
public class StaffAuthConverter {

	public StaffLoginResponse toLoginResponse(Staff staff, String accessToken, long expiresIn) {
		return new StaffLoginResponse(
			accessToken,
			"Bearer",
			expiresIn,
			new StaffLoginResponse.StaffInfo(
				staff.getStaffId(),
				staff.getLoginId(),
				staff.getName(),
				staff.getRole().name(),
				staff.getDepartment()
			)
		);
	}

	public StaffLogoutResponse toLogoutResponse() {
		return new StaffLogoutResponse(true);
	}
}
