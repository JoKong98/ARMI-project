package com.armi.project.domain.bedstation.entity;

import java.time.OffsetDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

@Entity
@Getter
@Table(
	name = "bed_stations",
	uniqueConstraints = @UniqueConstraint(
		name = "uq_bed_stations_room_bed",
		columnNames = {"room_code", "bed_number"}
	)
)
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class BedStation {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "bed_station_id")
	private Long bedStationId;

	@Column(name = "room_code", nullable = false, length = 20)
	private String roomCode;

	@Column(name = "bed_number", nullable = false, length = 10)
	private String bedNumber;

	@Column(name = "tablet_id", unique = true, length = 20)
	private String tabletId;

	@Column(name = "robot_id", unique = true, length = 20)
	private String robotId;

	@Column(name = "patient_id", unique = true)
	private Long patientId;

	@Enumerated(EnumType.STRING)
	@Column(name = "bed_station_status", nullable = false, length = 20)
	private BedStationStatus bedStationStatus;

	@Column(name = "updated_at", nullable = false)
	private OffsetDateTime updatedAt;

	private BedStation(String roomCode, String bedNumber) {
		this.roomCode = roomCode;
		this.bedNumber = bedNumber;
		this.bedStationStatus = BedStationStatus.ACTIVE;
		this.updatedAt = OffsetDateTime.now();
	}

	public static BedStation create(String roomCode, String bedNumber) {
		return new BedStation(roomCode, bedNumber);
	}

	public void assignTablet(String tabletId) {
		this.tabletId = tabletId;
		this.updatedAt = OffsetDateTime.now();
	}

	public void assignRobot(String robotId) {
		this.robotId = robotId;
		this.updatedAt = OffsetDateTime.now();
	}

	public void assignPatient(Long patientId) {
		this.patientId = patientId;
		this.updatedAt = OffsetDateTime.now();
	}

	public void deactivate() {
		this.bedStationStatus = BedStationStatus.INACTIVE;
		this.updatedAt = OffsetDateTime.now();
	}

	public void activate() {
		this.bedStationStatus = BedStationStatus.ACTIVE;
		this.updatedAt = OffsetDateTime.now();
	}
}
