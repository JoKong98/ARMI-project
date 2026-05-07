package com.armi.project.domain.staff.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.staff.entity.Staff;
import com.armi.project.domain.staff.exception.StaffErrorCode;
import com.armi.project.domain.staff.repository.StaffRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class StaffServiceImpl implements StaffService {

	private final StaffRepository staffRepository;

	@Override
	@Transactional(readOnly = true)
	public Staff getByLoginId(String loginId) {
		return staffRepository.findByLoginId(loginId)
			.orElseThrow(() -> new BusinessException(StaffErrorCode.INVALID_CREDENTIALS));
	}
}
