CREATE TABLE IF NOT EXISTS patient_memories (
  memory_id UUID PRIMARY KEY,

  patient_id BIGINT NOT NULL,
  session_id BIGINT NOT NULL,
  source_request_ids BIGINT[] NOT NULL,
  source_chat_message_ids BIGINT[] NOT NULL,

  tablet_id VARCHAR(50),
  bed_station_id BIGINT,
  session_started_at TIMESTAMPTZ NOT NULL,
  session_ended_at TIMESTAMPTZ,

  memory_category VARCHAR(30) NOT NULL,
  memory_type VARCHAR(50) NOT NULL,

  content TEXT NOT NULL,
  chunk_text TEXT NOT NULL,
  evidence_snippet TEXT,

  importance INTEGER NOT NULL,
  confidence NUMERIC(4,3) NOT NULL,

  memory_hash VARCHAR(64) NOT NULL,
  vector_datapoint_id VARCHAR(100) NOT NULL,
  embedding_model VARCHAR(100) NOT NULL,

  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  deleted_at TIMESTAMPTZ,

  CONSTRAINT chk_patient_memories_memory_category
    CHECK (memory_category IN ('PROFILE', 'EPISODIC', 'CORRECTION')),
  CONSTRAINT chk_patient_memories_importance
    CHECK (importance BETWEEN 1 AND 5),
  CONSTRAINT chk_patient_memories_confidence
    CHECK (confidence >= 0 AND confidence <= 1),
  CONSTRAINT chk_patient_memories_source_request_ids
    CHECK (array_length(source_request_ids, 1) > 0),
  CONSTRAINT chk_patient_memories_source_chat_message_ids
    CHECK (array_length(source_chat_message_ids, 1) > 0)
);

CREATE INDEX IF NOT EXISTS idx_patient_memories_patient_id
  ON patient_memories(patient_id);

CREATE INDEX IF NOT EXISTS idx_patient_memories_session_id
  ON patient_memories(session_id);

CREATE INDEX IF NOT EXISTS idx_patient_memories_category_type
  ON patient_memories(memory_category, memory_type);

CREATE INDEX IF NOT EXISTS idx_patient_memories_vector_datapoint_id
  ON patient_memories(vector_datapoint_id);

CREATE INDEX IF NOT EXISTS idx_patient_memories_created_at
  ON patient_memories(created_at);

CREATE UNIQUE INDEX IF NOT EXISTS uq_patient_memories_patient_hash_active
  ON patient_memories(patient_id, memory_hash)
  WHERE deleted_at IS NULL;
