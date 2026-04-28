package com.armi.project.domain.prohibiteditem.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.prohibiteditem.entity.ProhibitedItem;

public interface ProhibitedItemRepository extends JpaRepository<ProhibitedItem, Long> {
}
