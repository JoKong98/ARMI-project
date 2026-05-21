package com.armi.project.domain.prohibiteditem.entity;

import java.time.OffsetDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

@Entity
@Getter
@Table(name = "prohibited_items")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class ProhibitedItem {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "prohibited_item_id")
	private Long prohibitedItemId;

	@Column(name = "item_name", nullable = false, length = 100)
	private String itemName;

	@Enumerated(EnumType.STRING)
	@Column(name = "category", nullable = false, length = 50)
	private ProhibitedItemCategory category;

	@Column(name = "reason", nullable = false, columnDefinition = "TEXT")
	private String reason;

	@Enumerated(EnumType.STRING)
	@Column(name = "prohibited_item_status", nullable = false, length = 20)
	private ProhibitedItemStatus prohibitedItemStatus;

	@Column(name = "created_at", nullable = false)
	private OffsetDateTime createdAt;

	@Column(name = "updated_at", nullable = false)
	private OffsetDateTime updatedAt;

	private ProhibitedItem(String itemName, ProhibitedItemCategory category, String reason) {
		this.itemName = itemName;
		this.category = category;
		this.reason = reason;
		this.prohibitedItemStatus = ProhibitedItemStatus.ACTIVE;
		this.createdAt = OffsetDateTime.now();
		this.updatedAt = OffsetDateTime.now();
	}

	public static ProhibitedItem create(String itemName, ProhibitedItemCategory category, String reason) {
		return new ProhibitedItem(itemName, category, reason);
	}

	public void deactivate() {
		this.prohibitedItemStatus = ProhibitedItemStatus.INACTIVE;
		this.updatedAt = OffsetDateTime.now();
	}

	public void activate() {
		this.prohibitedItemStatus = ProhibitedItemStatus.ACTIVE;
		this.updatedAt = OffsetDateTime.now();
	}

	public void updateReason(String reason) {
		this.reason = reason;
		this.updatedAt = OffsetDateTime.now();
	}
}
