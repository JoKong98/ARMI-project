FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LLM_PROVIDER=mock \
    USE_MOCK_CLIENTS=false

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import json, os, urllib.request; token=os.getenv('SPRING_TO_AGENT_TOKEN') or os.getenv('AGENT_OUTBOUND_TOKEN') or os.getenv('AGENT_INTERNAL_TOKEN'); header=os.getenv('INTERNAL_API_TOKEN_HEADER') or 'X-Internal-Token'; path='/internal/api/v1/agent/health' if token else '/health'; req=urllib.request.Request(f'http://127.0.0.1:8000{path}'); req.add_header(header, f'Bearer {token}' if token and header.lower() == 'authorization' else token) if token else None; data=json.load(urllib.request.urlopen(req, timeout=3)); health=data.get('data') or {}; raise SystemExit(0 if data.get('success') is True and health.get('ready') is True and health.get('agentStatus') == 'READY' else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
