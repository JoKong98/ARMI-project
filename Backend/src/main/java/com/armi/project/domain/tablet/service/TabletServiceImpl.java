package com.armi.project.domain.tablet.service;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.tablet.entity.Tablet;
import com.armi.project.domain.tablet.entity.TabletStatus;
import com.armi.project.domain.tablet.exception.TabletErrorCode;
import com.armi.project.domain.tablet.repository.TabletRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class TabletServiceImpl implements TabletService {

	private final TabletRepository tabletRepository;

	@Override
	@Transactional(readOnly = true)
	public Tablet getActiveTablet(String tabletId) {
		Tablet tablet = tabletRepository.findById(tabletId)
			.orElseThrow(() -> new BusinessException(TabletErrorCode.TABLET_NOT_FOUND));

		if (tablet.getTabletStatus() != TabletStatus.ACTIVE) {
			throw new BusinessException(TabletErrorCode.INACTIVE_TABLET);
		}

		return tablet;
	}
}
