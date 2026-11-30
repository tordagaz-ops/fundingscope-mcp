FROM python:3.12-slim

# stdio-мост к https://fundingscope.tech/mcp: без зависимостей, только stdlib.
WORKDIR /app
COPY tools.json bridge.py ./

# MCP говорит по stdin/stdout — буферизация ломает протокол.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Каталоги MCP-серверов запускают образ без аргументов и общаются по stdio.
ENTRYPOINT ["python", "/app/bridge.py"]
