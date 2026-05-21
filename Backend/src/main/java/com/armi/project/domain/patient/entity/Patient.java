package com.armi.project.domain.patient.entity;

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
@Table(name = "patients")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class Patient {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "patient_id")
	private Long patientId;

	@Column(nullable = false, length = 50)
	private String name;

	@Column(nullable = false)
	private Integer age;

	@Enumerated(EnumType.STRING)
	@Column(nullable = false, length = 10)
	private Sex sex;

	@Enumerated(EnumType.STRING)
	@Column(name = "patient_status", nullable = false, length = 20)
	private PatientStatus patientStatus;

	@Column(name = "created_at", nullable = false)
	private OffsetDateTime createdAt;

	@Column(name = "updated_at", nullable = false)
	private OffsetDateTime updatedAt;

	@Column(name = "deleted_at")
	private OffsetDateTime deletedAt;

	@Column(name = "voice_registered", nullable = false)
	private Boolean voiceRegistered;

	private Patient(String name, Integer age, Sex sex) {
		OffsetDateTime now = OffsetDateTime.now();

		this.name = name;
		this.age = age;
		this.sex = sex;
		this.patientStatus = PatientStatus.ADMITTED;
		this.createdAt = now;
		this.updatedAt = now;
		this.voiceRegistered = false;
	}

	public static Patient create(String name, Integer age, Sex sex) {
		return new Patient(name, age, sex);
	}

	public void discharge() {
		this.patientStatus = PatientStatus.DISCHARGED;
		this.updatedAt = OffsetDateTime.now();
	}

	public void registerVoice() {
		this.voiceRegistered = true;
		this.updatedAt = OffsetDateTime.now();
	}

	public void delete() {
		this.deletedAt = OffsetDateTime.now();
		this.updatedAt = OffsetDateTime.now();
	}
}
