package com.armi.project.domain.quickaction.entity;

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
@Table(name = "quick_actions")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class QuickAction {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "quick_action_id")
	private Long quickActionId;

	@Column(name = "code", nullable = false, length = 30)
	private String code;

	@Column(name = "label", nullable = false, length = 50)
	private String label;

	@Column(name = "display_order", nullable = false)
	private Integer displayOrder;

	@Enumerated(EnumType.STRING)
	@Column(name = "quick_action_status", nullable = false, length = 20)
	private QuickActionStatus quickActionStatus;

	private QuickAction(String code, String label, Integer displayOrder) {
		this.code = code;
		this.label = label;
		this.displayOrder = displayOrder;
		this.quickActionStatus = QuickActionStatus.ACTIVE;
	}

	public static QuickAction create(String code, String label, Integer displayOrder) {
		return new QuickAction(code, label, displayOrder);
	}
}
