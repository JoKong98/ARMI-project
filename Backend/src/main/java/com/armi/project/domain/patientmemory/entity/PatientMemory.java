package com.armi.project.domain.patientmemory.entity;

import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.UUID;

import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

@Entity
@Getter
@Table(name = "patient_memories")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class PatientMemory {

	@Id
	@Column(name = "memory_id")
	private UUID memoryId;

	@Column(name = "patient_id", nullable = false)
	private Long patientId;

	@Column(name = "session_id", nullable = false)
	private Long sessionId;

	@Column(name = "tablet_id", nullable = false, length = 20)
	private String tabletId;

	@Column(name = "bed_station_id")
	private Long bedStationId;

	@Column(name = "session_started_at", nullable = false)
	private OffsetDateTime sessionStartedAt;

	@Column(name = "session_ended_at")
	private OffsetDateTime sessionEndedAt;

	@Column(name = "memory_category", nullable = false, length = 30)
	private String memoryCategory;

	@Column(name = "memory_type", nullable = false, length = 30)
	private String memoryType;

	@Column(name = "content", nullable = false)
	private String content;

	@Column(name = "chunk_text", nullable = false)
	private String chunkText;

	@Column(name = "evidence_snippet", nullable = false)
	private String evidenceSnippet;

	@JdbcTypeCode(SqlTypes.ARRAY)
	@Column(name = "source_request_ids", nullable = false, columnDefinition = "bigint[]")
	private Long[] sourceRequestIds;

	@JdbcTypeCode(SqlTypes.ARRAY)
	@Column(name = "source_chat_message_ids", nullable = false, columnDefinition = "bigint[]")
	private Long[] sourceChatMessageIds;

	@Column(name = "importance", nullable = false)
	private Integer importance;

	@Column(name = "confidence", nullable = false, precision = 4, scale = 3)
	private BigDecimal confidence;

	@Column(name = "embedding_model", nullable = false, length = 100)
	private String embeddingModel;

	@Column(name = "created_at", nullable = false)
	private OffsetDateTime createdAt;

	@Column(name = "deleted_at")
	private OffsetDateTime deletedAt;

	private PatientMemory(
		UUID memoryId,
		Long patientId,
		Long sessionId,
		String tabletId,
		Long bedStationId,
		OffsetDateTime sessionStartedAt,
		OffsetDateTime sessionEndedAt,
		String memoryCategory,
		String memoryType,
		String content,
		String chunkText,
		String evidenceSnippet,
		Long[] sourceRequestIds,
		Long[] sourceChatMessageIds,
		Integer importance,
		BigDecimal confidence,
		String embeddingModel
	) {
		this.memoryId = memoryId;
		this.patientId = patientId;
		this.sessionId = sessionId;
		this.tabletId = tabletId;
		this.bedStationId = bedStationId;
		this.sessionStartedAt = sessionStartedAt;
		this.sessionEndedAt = sessionEndedAt;
		this.memoryCategory = memoryCategory;
		this.memoryType = memoryType;
		this.content = content;
		this.chunkText = chunkText;
		this.evidenceSnippet = evidenceSnippet;
		this.sourceRequestIds = sourceRequestIds;
		this.sourceChatMessageIds = sourceChatMessageIds;
		this.importance = importance;
		this.confidence = confidence;
		this.embeddingModel = embeddingModel;
		this.createdAt = OffsetDateTime.now();
	}

	public static PatientMemory create(
		UUID memoryId,
		Long patientId,
		Long sessionId,
		String tabletId,
		Long bedStationId,
		OffsetDateTime sessionStartedAt,
		OffsetDateTime sessionEndedAt,
		String memoryCategory,
		String memoryType,
		String content,
		String chunkText,
		String evidenceSnippet,
		Long[] sourceRequestIds,
		Long[] sourceChatMessageIds,
		Integer importance,
		BigDecimal confidence,
		String embeddingModel
	) {
		return new PatientMemory(
			memoryId, patientId, sessionId, tabletId, bedStationId,
			sessionStartedAt, sessionEndedAt, memoryCategory, memoryType,
			content, chunkText, evidenceSnippet, sourceRequestIds, sourceChatMessageIds,
			importance, confidence, embeddingModel
		);
	}
}
