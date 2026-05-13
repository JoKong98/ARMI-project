# Memory Worker

Independent FastAPI service for long-term memory ingestion.

This service receives session conversation payloads from Spring after a session ends.
It runs separately from `ai-agent` so memory extraction, embedding, and vector storage can be
deployed and scaled independently.

## Local Run

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8001
```

## Health

```bash
curl http://localhost:8001/health
curl -H "X-Internal-Token: local-outbound-token" \
  http://localhost:8001/internal/api/v1/agent/memory/health
```

## Internal Token

Spring -> Memory Worker requests use the same internal token header as the Agent service.

Supported environment variables:

- `SPRING_TO_AGENT_TOKEN`
- `AGENT_OUTBOUND_TOKEN`
- `AGENT_INTERNAL_TOKEN`
- `INTERNAL_API_TOKEN_HEADER` defaults to `X-Internal-Token`
- `MEMORY_EXTRACTOR_PROVIDER` defaults to `mock`; use `llm` for real extraction
- `MEMORY_LLM_BASE_URL`, `MEMORY_LLM_MODEL`, and optionally `MEMORY_LLM_API_KEY`
  configure the LLM extractor
- `MEMORY_METADATA_STORE` defaults to `memory`; use `postgres` for Cloud SQL/PostgreSQL
- `MEMORY_DB_DSN` is required when `MEMORY_METADATA_STORE=postgres`
- `MEMORY_EMBEDDING_PROVIDER` defaults to `mock`; use `vertex` for Vertex AI embeddings
- `MEMORY_VECTOR_STORE` defaults to `mock`; use `vertex` for Vertex AI Vector Search
- `GCP_PROJECT_ID`, `GCP_LOCATION`, and `VERTEX_VECTOR_INDEX_NAME` are required for
  Vertex AI Vector Search upserts

## Docker

```bash
docker build -t care-memory-worker:latest .
docker run --env-file .env -p 8001:8000 care-memory-worker:latest
```

## GCP Deployment Shape

Deploy this service separately from `ai-agent`.

- `care-agent`: `ai-agent` service for `/internal/api/v1/agent/plan`
- `care-memory-worker`: this service for `/internal/api/v1/agent/memory/session`

Use Gateway or Load Balancer path routing so Spring can keep one Agent base URL.
