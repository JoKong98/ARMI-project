package com.armi.project.domain.quickaction.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.quickaction.entity.QuickAction;
import com.armi.project.domain.quickaction.entity.QuickActionStatus;

public interface QuickActionRepository extends JpaRepository<QuickAction, Long> {

	List<QuickAction> findByQuickActionStatusOrderByDisplayOrderAsc(QuickActionStatus quickActionStatus);
}
