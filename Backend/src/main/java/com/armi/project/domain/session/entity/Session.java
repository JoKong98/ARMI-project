package com.armi.project.domain.session.entity;

import java.time.OffsetDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

@Entity
@Getter
@Table(name = "sessions")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class Session {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "session_id")
	private Long sessionId;

	@Column(name = "patient_id", nullable = false)
	private Long patientId;

	@Column(name = "tablet_id", nullable = false, length = 20)
	private String tabletId;

	@Column(name = "bed_station_id")
	private Long bedStationId;

	@Column(name = "started_at", nullable = false)
	private OffsetDateTime startedAt;

	@Column(name = "ended_at")
	private OffsetDateTime endedAt;

	private Session(Long patientId, String tabletId, Long bedStationId) {
		this.patientId = patientId;
		this.tabletId = tabletId;
		this.bedStationId = bedStationId;
		this.startedAt = OffsetDateTime.now();
	}

	public static Session create(Long patientId, String tabletId, Long bedStationId) {
		return new Session(patientId, tabletId, bedStationId);
	}

	public void end() {
		this.endedAt = OffsetDateTime.now();
	}
}
