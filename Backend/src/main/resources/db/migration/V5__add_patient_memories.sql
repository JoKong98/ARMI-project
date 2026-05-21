CREATE TABLE patient_memories (
    memory_id UUID PRIMARY KEY,
    patient_id BIGINT NOT NULL,
    session_id BIGINT NOT NULL,
    tablet_id VARCHAR(20) NOT NULL,
    bed_station_id BIGINT NULL,
    session_started_at TIMESTAMPTZ NOT NULL,
    session_ended_at TIMESTAMPTZ NULL,
    memory_category VARCHAR(30) NOT NULL,
    memory_type VARCHAR(30) NOT NULL,
    content TEXT NOT NULL,
    chunk_text TEXT NOT NULL,
    evidence_snippet TEXT NOT NULL,
    source_request_ids BIGINT[] NOT NULL,
    source_chat_message_ids BIGINT[] NOT NULL,
    importance INT NOT NULL,
    confidence NUMERIC(4, 3) NOT NULL,
    embedding_model VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ NULL,

    CONSTRAINT fk_patient_memories_patient
        FOREIGN KEY (patient_id)
            REFERENCES patients(patient_id)
);

CREATE INDEX idx_patient_memories_patient_id
    ON patient_memories (patient_id)
    WHERE deleted_at IS NULL;
