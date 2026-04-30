package com.armi.project.domain.quickaction.service;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.domain.quickaction.entity.QuickAction;
import com.armi.project.domain.quickaction.entity.QuickActionStatus;
import com.armi.project.domain.quickaction.repository.QuickActionRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class QuickActionServiceImpl implements QuickActionService {

	private final QuickActionRepository quickActionRepository;

	@Override
	@Transactional(readOnly = true)
	public List<QuickAction> getActiveQuickActions() {
		return quickActionRepository.findByQuickActionStatusOrderByDisplayOrderAsc(QuickActionStatus.ACTIVE);
	}
}
