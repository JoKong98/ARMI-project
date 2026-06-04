package com.armi.project.domain.prohibiteditem.repository;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.prohibiteditem.entity.ProhibitedItem;
import com.armi.project.domain.prohibiteditem.entity.ProhibitedItemStatus;

public interface ProhibitedItemRepository extends JpaRepository<ProhibitedItem, Long> {

	Optional<ProhibitedItem> findByItemNameAndProhibitedItemStatus(
		String itemName,
		ProhibitedItemStatus prohibitedItemStatus
	);
}
