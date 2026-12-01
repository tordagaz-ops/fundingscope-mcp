FROM python:3.12-slim

# stdio-мост к https://fundingscope.tech/mcp: без зависимостей, только stdlib.
WORKDIR /app
COPY src/ ./src/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app/src

# Каталоги MCP-серверов запускают образ без аргументов и общаются по stdio.
ENTRYPOINT ["python", "-m", "fundingscope_mcp"]
