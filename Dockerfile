FROM python:3.11-slim

WORKDIR /app
COPY mcp_server.py sample_payload.json ./

ENV PYTHONUNBUFFERED=1
ENTRYPOINT ["python3", "/app/mcp_server.py"]
